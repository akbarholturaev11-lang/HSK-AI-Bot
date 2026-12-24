"""`/i/<code>`: the one web address behind the friend link and its QR.

It only redirects, so a shared link or a printed QR never breaks: a learner
signed in to HSK AI in this browser gets "add friend", everybody else the invite
page. That page knows what opened it and goes on by itself: to the Android app, or
to the Telegram bot (`friendRoute` in `desktop-download-page.js`). It shows no name
and creates nothing. An installed Android app opens these addresses before any
browser once `/.well-known/assetlinks.json` names it.
"""
from __future__ import annotations

import logging
import re

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.services.course_friends_service import is_open, link_open
from app.services.pwa_auth_service import PWA_KNOWN_COOKIE, PWA_SESSION_COOKIE, PwaAuthError, PwaAuthService

logger = logging.getLogger(__name__)

ANDROID_PACKAGE = "com.pomp.hskai"
_CODE = re.compile(r"[0-9a-f]{8}")
_FINGERPRINT = re.compile(r"(?:[0-9A-F]{2}:){31}[0-9A-F]{2}")
_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex"}


def app_link_fingerprints(settings_obj) -> list[str]:
    """SHA-256 of the certificates that sign the published app; none until the owner sets them."""
    raw = str(getattr(settings_obj, "ANDROID_APP_LINK_SHA256", "") or "")
    return [part for part in (item.strip().upper() for item in raw.split(",")) if _FINGERPRINT.fullmatch(part)]


def create_friend_link_router(*, session_factory, settings_obj):
    router = APIRouter(tags=["friend-link"])

    async def signed_in_learner_has_friends(request: Request) -> bool:
        cookie = request.cookies.get(PWA_SESSION_COOKIE)
        if not cookie:
            return False
        try:
            async with session_factory() as session:
                user, _ = await PwaAuthService(session, settings_obj).actor(cookie)
                return is_open(settings_obj, user)
        except PwaAuthError:
            return False
        except Exception:  # the invite page still works
            logger.exception("Friend link could not read the browser session")
            return False

    @router.api_route("/i/{code}", methods=["GET", "HEAD"], include_in_schema=False)
    async def friend_link(code: str, request: Request):
        code = code.lower()
        if not _CODE.fullmatch(code):
            target = "/apps"
        elif not link_open(settings_obj):
            target = f"/apps?ref={code}&mode=trial"
        elif await signed_in_learner_has_friends(request):
            target = f"/iphone-pwa/course?friend={code}"
        else:
            target = f"/apps?ref={code}&mode=trial&friend=1"
            if request.cookies.get(PWA_KNOWN_COOKIE):
                # No page can see an app on the iPhone Home Screen. This browser
                # had HSK AI, so the app is probably there: let the learner choose.
                target += "&known=1"
        return RedirectResponse(target, status_code=302, headers=_HEADERS)

    @router.get("/.well-known/assetlinks.json", include_in_schema=False)
    async def android_asset_links():
        fingerprints = app_link_fingerprints(settings_obj)
        links = [{
            "relation": ["delegate_permission/common.handle_all_urls"],
            "target": {"namespace": "android_app", "package_name": ANDROID_PACKAGE,
                       "sha256_cert_fingerprints": fingerprints},
        }] if fingerprints else []
        return JSONResponse(links, headers={"Cache-Control": "public, max-age=3600"})

    return router
