#!/usr/bin/env python3
"""Submit a verified HSK AI AAB using one explicitly authorized Play edit.

Run only from the manual Play preflight workflow. No automatic retry of writes,
no tester/country/listing mutations, no R2 publication, no release-history writes.
A successful commit means submitted to Google, not published.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

PACKAGE = "com.pomp.hskai"
BASE = f"https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{PACKAGE}"
UPLOAD_BASE = f"https://androidpublisher.googleapis.com/upload/androidpublisher/v3/applications/{PACKAGE}"
TRACKS = ("alpha", "production")
PUBLISHED = "RELEASE_LIFECYCLE_STATE_PUBLISHED"
MAX_CODE = 2_000_000_000


class ReleaseError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ReleaseError("Unexpected API redirect; request stopped")


def require(ok, message):
    if not ok:
        raise ReleaseError(message)


def verify_artifact(aab: Path, report: Path, expected_code: int) -> tuple[bytes, dict]:
    facts = json.loads(report.read_text(encoding="utf-8"))
    require(facts.get("package") == PACKAGE, "Wrong package in verified report")
    require(type(expected_code) is int and 0 < expected_code <= MAX_CODE, "Invalid approved versionCode")
    require(type(facts.get("version_code")) is int and facts["version_code"] == expected_code,
            "Approved versionCode differs from verified AAB")
    name = facts.get("version_name")
    require(isinstance(name, str) and 0 < len(name) <= 50 and not re.search(r"debug|qa", name, re.I),
            "Invalid release version name")
    require(aab.is_file() and aab.suffix == ".aab" and 0 < aab.stat().st_size <= 200 * 1024 * 1024,
            "Missing or oversized verified AAB")
    payload = aab.read_bytes()
    require(hashlib.sha256(payload).hexdigest() == facts.get("aab_sha256"), "AAB changed after verification")
    return payload, facts


def api_client(token):
    require(bool(token), "Play access token missing")
    opener = build_opener(NoRedirect())

    def request(method, url, *, body=None, media=None):
        require(url.startswith(BASE + "/") or url.startswith(UPLOAD_BASE + "/"),
                "Unexpected API destination")
        headers = {"Authorization": f"Bearer {token}"}
        data = None
        if media is not None:
            data = media
            headers["Content-Type"] = "application/octet-stream"
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        try:
            with opener.open(Request(url, data=data, headers=headers, method=method),
                             timeout=300 if media is not None else 45) as response:
                raw = response.read(2_000_001)
                require(len(raw) <= 2_000_000, "API response too large")
                return json.loads(raw) if raw else {}
        except HTTPError as exc:
            # Do not log request headers, tokens, or arbitrary Google error bodies.
            raise ReleaseError(f"Google Play {method} failed (HTTP {exc.code})") from None
        except (URLError, TimeoutError, OSError) as exc:
            raise ReleaseError(f"Google Play {method} transport failed ({type(exc).__name__})") from None

    return request


def check_published_track(request, track):
    result = request("GET", f"{BASE}/tracks/{track}/releases")
    require(isinstance(result, dict) and set(result) <= {"releases"}, "Unexpected live release response")
    releases = result.get("releases", [])
    require(isinstance(releases, list) and len(releases) <= 20, "Unexpected live release response")
    for item in releases:
        require(isinstance(item, dict) and item.get("track") == track, "Unexpected release track")
        require(item.get("releaseLifecycleState") == PUBLISHED,
                f"{track} has unpublished/review changes; resolve in Console before submission")


def numeric_code(value):
    require(isinstance(value, (str, int)) and not isinstance(value, bool) and
            str(value).isdigit() and 0 < int(value) <= MAX_CODE, "Invalid existing versionCode")
    return int(value)


def submit(request, track: str, payload: bytes, facts: dict) -> None:
    require(track in TRACKS, "Unsupported track")
    code = facts["version_code"]
    digest = facts["aab_sha256"]
    # Read-only check BEFORE opening a write edit. Console changes not visible
    # here must also be checked by the owner; never edit Console concurrently.
    check_published_track(request, "alpha")
    check_published_track(request, "production")

    edit = request("POST", f"{BASE}/edits", body={})
    edit_id = edit.get("id")
    require(isinstance(edit_id, str) and re.fullmatch(r"[A-Za-z0-9_-]+", edit_id),
            "Unexpected edit ID")
    root = f"{BASE}/edits/{edit_id}"
    commit_attempted = False
    try:
        # Refuse to replace an unfinished/staged target rollout or an older code.
        target = request("GET", f"{root}/tracks/{track}")
        require(target.get("track") == track, "Unexpected target track")
        releases = target.get("releases", [])
        require(isinstance(releases, list), "Invalid target release list")
        for release in releases:
            require(release.get("status") == "completed", "Target has a non-completed release")
            for old_code in release.get("versionCodes", []):
                require(code > numeric_code(old_code), "Target already has this or newer version")

        bundles = request("GET", f"{root}/bundles").get("bundles", [])
        apks = request("GET", f"{root}/apks").get("apks", [])
        require(isinstance(bundles, list) and isinstance(apks, list), "Invalid artifact inventory")
        matches = []
        for bundle in bundles:
            old_code = numeric_code(bundle.get("versionCode"))
            require(code >= old_code, "A newer Play bundle already exists")
            if old_code == code:
                require(bundle.get("sha256") == digest, "Existing versionCode has different AAB bytes")
                matches.append(bundle)
        for apk in apks:
            require(code > numeric_code(apk.get("versionCode")), "Existing APK has equal/newer versionCode")
        require(len(matches) <= 1, "Duplicate bundle metadata")
        if not matches:
            uploaded = request("POST",
                               f"{UPLOAD_BASE}/edits/{edit_id}/bundles?uploadType=media",
                               media=payload)
            require(numeric_code(uploaded.get("versionCode")) == code and
                    uploaded.get("sha256") == digest, "Google upload version/hash mismatch")

        request("PUT", f"{root}/tracks/{track}", body={
            "track": track,
            "releases": [{"name": facts["version_name"], "versionCodes": [str(code)],
                          "status": "completed"}],
        })
        request("POST", f"{root}:validate")
        # Never use the API default: it cancels changes already in review.
        # No retry or edit deletion after an uncertain commit.
        commit_attempted = True
        request("POST", f"{root}:commit?changesInReviewBehavior=ERROR_IF_IN_REVIEW")
    except Exception:
        if not commit_attempted:
            try:
                request("DELETE", root)
            except Exception:
                print("Own uncommitted edit cleanup failed; inspect Play Console.", file=sys.stderr)
        else:
            print("Commit outcome may be uncertain; inspect Play Console before retrying.", file=sys.stderr)
        raise


def service_account_token():
    # Use the service account's signed OAuth grant directly rather than
    # IAM impersonation; no Token Creator role on itself is required.
    from google.auth.transport.requests import Request as GoogleAuthRequest
    from google.oauth2 import service_account

    try:
        info = json.loads(os.environ["PLAY_SERVICE_ACCOUNT_JSON"])
        require(info.get("type") == "service_account" and
                info.get("token_uri") == "https://oauth2.googleapis.com/token",
                "Unexpected service account credential format")
        credentials = service_account.Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/androidpublisher"])
        credentials.refresh(GoogleAuthRequest())
        require(bool(credentials.token), "Missing OAuth access token")
        return credentials.token
    except Exception as exc:
        # Never print credential material or arbitrary authentication responses.
        raise ReleaseError(f"Google OAuth authentication failed ({type(exc).__name__})") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--auth-check", action="store_true")
    parser.add_argument("--track", choices=TRACKS)
    parser.add_argument("--version-code", type=int)
    parser.add_argument("--aab", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.auth_check:
        if any(value is not None for value in (args.track, args.version_code, args.aab, args.report)):
            parser.error("--auth-check cannot be combined with submission arguments")
        try:
            request = api_client(service_account_token())
            result = request("GET", f"{BASE}/tracks/alpha/releases")
            require(isinstance(result, dict) and set(result) <= {"releases"}
                    and isinstance(result.get("releases", []), list),
                    "Unexpected live release response")
        except (ReleaseError, ValueError, OSError, TypeError, KeyError) as exc:
            print(str(exc) if isinstance(exc, ReleaseError) else type(exc).__name__, file=sys.stderr)
            return 1
        print("Google Play alpha read-only access verified. No edit created.")
        return 0
    if any(value is None for value in (args.track, args.version_code, args.aab, args.report)):
        parser.error("submission requires --track, --version-code, --aab and --report")
    try:
        payload, facts = verify_artifact(args.aab, args.report, args.version_code)
        submit(api_client(service_account_token()), args.track, payload, facts)
    except (ReleaseError, ValueError, OSError, TypeError, KeyError) as exc:
        # Known ReleaseErrors contain only bounded diagnostics; other errors
        # are logged by type, not potentially sensitive response contents.
        print(str(exc) if isinstance(exc, ReleaseError) else type(exc).__name__, file=sys.stderr)
        return 1
    print(f"Submitted {PACKAGE} versionCode {args.version_code} to {args.track}; "
          "Google review/publication remains separate.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
