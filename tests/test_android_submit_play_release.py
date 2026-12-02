import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import android_submit_play_release as publisher

from scripts.android_submit_play_release import BASE, PACKAGE, PUBLISHED, ReleaseError, submit, verify_artifact

PAYLOAD = b"test bundle"
FACTS = {"package": PACKAGE, "version_code": 72, "version_name": "1.8.0",
         "aab_sha256": hashlib.sha256(PAYLOAD).hexdigest()}


class FakePlay:
    def __init__(self):
        self.calls = []
        self.pending = False
        self.existing = []
        self.target_codes = ["71"]
        self.bad_hash = False
        self.commit_error = False

    def __call__(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        if "/tracks/" in url and url.endswith("/releases"):
            track = url.split("/")[-2]
            return {"releases": [{"track": track, "releaseLifecycleState":
                                  "RELEASE_LIFECYCLE_STATE_IN_REVIEW" if self.pending else PUBLISHED}]}
        if url == BASE + "/edits":
            return {"id": "test-edit"}
        if method == "GET" and "/tracks/" in url:
            return {"track": url.split("/")[-1], "releases": [
                {"status": "completed", "versionCodes": self.target_codes}]}
        if method == "GET" and url.endswith("/bundles"):
            return {"bundles": self.existing}
        if method == "GET" and url.endswith("/apks"):
            return {}
        if "/bundles?uploadType=media" in url:
            return {"versionCode": 72, "sha256": "bad" if self.bad_hash else FACTS["aab_sha256"]}
        if ":commit" in url and self.commit_error:
            raise ReleaseError("uncertain commit")
        return {}


class PlaySubmissionTests(unittest.TestCase):
    def test_auth_check_reads_alpha_without_any_edit(self):
        api = FakePlay()
        with patch("sys.argv", ["publisher", "--auth-check"]), \
                patch.object(publisher, "service_account_token", return_value="fake"), \
                patch.object(publisher, "api_client", return_value=api):
            self.assertEqual(publisher.main(), 0)
        self.assertEqual(api.calls, [("GET", BASE + "/tracks/alpha/releases", {})])

    def test_auth_check_failure_never_falls_through_to_submission(self):
        with patch("sys.argv", ["publisher", "--auth-check"]), \
                patch.object(publisher, "service_account_token", side_effect=ReleaseError("denied")), \
                patch.object(publisher, "submit") as submit_mock:
            self.assertEqual(publisher.main(), 1)
        submit_mock.assert_not_called()

    def test_submit_only_exact_track_and_never_cancel_review(self):
        for track in ("alpha", "production"):
            with self.subTest(track=track):
                api = FakePlay()
                submit(api, track, PAYLOAD, FACTS)
                writes = [(m, u, kw) for m, u, kw in api.calls if m == "PUT"]
                self.assertEqual(len(writes), 1)
                self.assertTrue(writes[0][1].endswith("/tracks/" + track))
                self.assertEqual(writes[0][2]["body"]["releases"][0]["versionCodes"], ["72"])
                self.assertTrue(api.calls[-1][1].endswith(":commit?changesInReviewBehavior=ERROR_IF_IN_REVIEW"))

    def test_pending_changes_prevent_opening_edit(self):
        api = FakePlay()
        api.pending = True
        with self.assertRaises(ReleaseError):
            submit(api, "alpha", PAYLOAD, FACTS)
        self.assertTrue(all(call[0] == "GET" for call in api.calls))

    def test_equal_or_older_version_does_not_upload(self):
        api = FakePlay()
        api.target_codes = ["72"]
        with self.assertRaises(ReleaseError):
            submit(api, "alpha", PAYLOAD, FACTS)
        self.assertFalse(any("uploadType" in url or ":commit" in url for _, url, _ in api.calls))

    def test_existing_identical_bundle_is_reused(self):
        api = FakePlay()
        api.existing = [{"versionCode": 72, "sha256": FACTS["aab_sha256"]}]
        submit(api, "production", PAYLOAD, FACTS)
        self.assertFalse(any("uploadType" in url for _, url, _ in api.calls))

    def test_bad_upload_hash_never_commits(self):
        api = FakePlay()
        api.bad_hash = True
        with self.assertRaises(ReleaseError):
            submit(api, "alpha", PAYLOAD, FACTS)
        self.assertFalse(any(":commit" in url for _, url, _ in api.calls))
        self.assertEqual(api.calls[-1][0], "DELETE")

    def test_uncertain_commit_is_not_retried_or_deleted(self):
        api = FakePlay()
        api.commit_error = True
        with self.assertRaises(ReleaseError):
            submit(api, "production", PAYLOAD, FACTS)
        self.assertEqual(sum(":commit" in url for _, url, _ in api.calls), 1)
        self.assertFalse(any(m == "DELETE" for m, _, _ in api.calls))

    def test_verified_report_binds_exact_bytes_and_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            aab = Path(tmp) / "app.aab"
            report = Path(tmp) / "report.json"
            aab.write_bytes(PAYLOAD)
            report.write_text(json.dumps(FACTS))
            self.assertEqual(verify_artifact(aab, report, 72)[0], PAYLOAD)
            with self.assertRaises(ReleaseError):
                verify_artifact(aab, report, 73)
            aab.write_bytes(b"changed")
            with self.assertRaises(ReleaseError):
                verify_artifact(aab, report, 72)


class PlaySourceRunTests(unittest.TestCase):
    def setUp(self):
        from scripts.android_verify_play_source_run import verify_source
        self.verify_source = verify_source
        self.repo = "owner/repo"
        self.sha = "a" * 40
        self.run = {"id": 123, "path": ".github/workflows/android-play-preflight.yml",
                    "event": "workflow_dispatch", "status": "completed", "conclusion": "success",
                    "head_sha": self.sha, "head_repository": {"full_name": self.repo},
                    "head_branch": "release/play-closed-testing-1.7.31"}

    def test_exact_approved_preflight_accepted(self):
        self.verify_source(self.run, self.repo, "123", self.sha)

    def test_untrusted_or_incomplete_run_rejected(self):
        for key, value in (("id", 124), ("path", ".github/workflows/other.yml"),
                           ("event", "pull_request"), ("status", "in_progress"),
                           ("conclusion", "failure"), ("head_sha", "b" * 40),
                           ("head_repository", {"full_name": "fork/repo"}),
                           ("head_branch", "feature/untrusted")):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    self.verify_source(dict(self.run, **{key: value}), self.repo, "123", self.sha)


if __name__ == "__main__":
    unittest.main()
