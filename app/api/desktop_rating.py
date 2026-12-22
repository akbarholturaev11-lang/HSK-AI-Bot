"""Bearer-authenticated desktop adapter for the weekly league leaderboard.

``CourseGamificationService.leaderboard`` already powers the Telegram Mini App
rating screen. This router binds it to the user resolved from a verified desktop
session so both clients read the same league, the same weekly XP window and the
same ranking, with no second implementation.

Telegram IDs are dropped before the payload leaves the server: the desktop
webview never needs them and they are the one piece of personal data in the
response that the UI does not use.
"""

from __future__ import annotations

import logging
import hashlib
import hmac
from typing import Any, Callable

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.services.course_gamification_service import CourseGamificationService
from app.services.desktop_auth_service import DesktopAuthError, DesktopAuthService


logger = logging.getLogger(__name__)

MAX_LEADERBOARD_ITEMS = 50
MIN_TIMEZONE_OFFSET = -720
MAX_TIMEZONE_OFFSET = 840


class DesktopRatingError(RuntimeError):
    def __init__(self, code: str, *, status_code: int):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def _access_token(request: Request) -> str:
    value = str(request.headers.get("Authorization", "") or "")
    scheme, separator, token = value.partition(" ")
    if separator and scheme.lower() == "bearer":
        return token.strip()
    return ""


def _timezone_offset(request: Request) -> int | None:
    raw = request.query_params.get("tz")
    if raw is None:
        return None
    try:
        offset = int(raw)
    except (TypeError, ValueError) as exc:
        raise DesktopRatingError(
            "desktop_rating_request_invalid",
            status_code=422,
        ) from exc
    if offset < MIN_TIMEZONE_OFFSET or offset > MAX_TIMEZONE_OFFSET:
        raise DesktopRatingError("desktop_rating_request_invalid", status_code=422)
    return offset


def challenge_ref(telegram_id: Any, secret: str, *, user_id: Any = None) -> str:
    """An opaque stand-in for a learner on someone else's leaderboard.

    A challenge needs to name its opponent, and the leaderboard deliberately
    does not carry telegram ids. This is derived from the id and the server's
    own secret: it identifies a row without revealing who is behind it, and it
    is only ever resolved against a caller-visible leaderboard/referral row, so
    it cannot be used to reach a stranger.
    """

    try:
        real_telegram_id = int(telegram_id or 0)
        canonical = real_telegram_id <= 0
        identifier = int(user_id or 0) if canonical else real_telegram_id
    except (TypeError, ValueError):
        identifier = 0
    if identifier <= 0 or not secret:
        return ""
    digest = hmac.new(
        str(secret).encode("utf-8"),
        f"challenge:{'user:' if canonical else ''}{identifier}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest[:32]


def rows_without_ids(rows: Any, *, secret: str) -> list[dict[str, Any]]:
    """Learner rows for the web page: a signed reference instead of the ids."""

    return [
        {key: value for key, value in row.items() if key not in {"telegram_id", "user_id"}}
        | {"challenge_ref": challenge_ref(row.get("telegram_id"), secret, user_id=row.get("user_id"))}
        for row in rows or [] if isinstance(row, dict)
    ]


def visible_row(rows: Any, reference: str, *, secret: str) -> dict[str, Any] | None:
    """The row a reference stands for, only among rows the caller can see."""

    if not reference:
        return None
    return next((
        row for row in rows or [] if isinstance(row, dict)
        and hmac.compare_digest(
            challenge_ref(row.get("telegram_id"), secret, user_id=row.get("user_id")).encode("utf-8"),
            reference.encode("utf-8", "replace"),
        )
    ), None)


def _public_entry(entry: dict[str, Any], *, secret: str = "") -> dict[str, Any]:
    """Strip personal identifiers the desktop UI does not render."""

    return {
        "challenge_ref": challenge_ref(entry.get("telegram_id"), secret, user_id=entry.get("user_id")),
        "rank": int(entry.get("rank") or 0),
        "name": str(entry.get("name") or "").strip()[:40],
        "username": str(entry.get("username") or "").strip()[:32],
        "avatar_key": str(entry.get("avatar_key") or "").strip()[:32],
        "xp": int(entry.get("xp") or 0),
        "league_points": int(entry.get("league_points") or 0),
        "total_xp": int(entry.get("total_xp") or 0),
        "course_level": str(entry.get("course_level") or "").strip()[:32],
        "completed_lessons": int(entry.get("completed_lessons") or 0),
        "is_paid": bool(entry.get("is_paid")),
        "is_current_user": bool(entry.get("is_current_user")),
    }


def _public_payload(result: dict[str, Any], *, secret: str = "") -> dict[str, Any]:
    entries = result.get("leaderboard")
    rows = (
        [_public_entry(item, secret=secret) for item in entries if isinstance(item, dict)]
        if isinstance(entries, list)
        else []
    )
    return {
        "ok": True,
        "rank": int(result.get("rank") or 0),
        "league": str(result.get("league") or ""),
        "league_size": int(result.get("league_size") or 0),
        "xp": int(result.get("xp") or 0),
        "weekly_xp": int(result.get("weekly_xp") or 0),
        "daily_xp": int(result.get("daily_xp") or 0),
        "streak": int(result.get("streak") or 0),
        "longest_streak": int(result.get("longest_streak") or 0),
        "week_start": str(result.get("week_start") or ""),
        "week_activity_dates": list(result.get("week_activity_dates") or []),
        "weekly_reset_day": str(result.get("weekly_reset_day") or ""),
        "weekly_reset_seconds": int(result.get("weekly_reset_seconds") or 0),
        "leaderboard": rows,
    }


def _error_response(
    error: DesktopAuthError | DesktopRatingError,
) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code,
        content={"ok": False, "error": error.code},
        headers={"Cache-Control": "no-store"},
    )


def create_desktop_rating_router(
    *,
    session_factory,
    settings_obj,
    service_factory: Callable[..., CourseGamificationService] = CourseGamificationService,
) -> APIRouter:
    router = APIRouter(tags=["desktop-rating"])

    @router.get("/api/v3/desktop/rating/leaderboard")
    async def desktop_rating_leaderboard(request: Request):
        try:
            unexpected = set(request.query_params) - {"tz"}
            if unexpected:
                raise DesktopRatingError(
                    "desktop_rating_request_invalid",
                    status_code=422,
                )
            timezone_offset = _timezone_offset(request)
            async with session_factory() as session:
                context = await DesktopAuthService(session, settings_obj).authenticate(
                    _access_token(request)
                )
                user = context.user
                if not user:
                    raise DesktopRatingError(
                        "desktop_rating_user_not_found",
                        status_code=404,
                    )
                result = await service_factory(session).leaderboard(
                    user,
                    limit=MAX_LEADERBOARD_ITEMS,
                    timezone_offset_minutes=timezone_offset,
                )
                await session.commit()
            return JSONResponse(
                content=_public_payload(result),
                headers={"Cache-Control": "no-store"},
            )
        except (DesktopAuthError, DesktopRatingError) as exc:
            return _error_response(exc)
        except Exception:
            logger.exception("Desktop rating leaderboard failed")
            return _error_response(
                DesktopRatingError(
                    "desktop_rating_unavailable",
                    status_code=503,
                )
            )

    return router
