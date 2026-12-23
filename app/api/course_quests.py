"""Quests on the three learner surfaces: opening a chest and the week with a friend. The page itself is drawn
from the course map."""
from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.background import BackgroundTask

from app.api.course_adaptive import HEADERS, _RequestError, _payload, authenticated_course_user
from app.services.course_friend_quest_service import FriendQuestError, FriendQuests, ring
from app.services.course_friends_service import FriendsError
from app.services.course_quests_service import CourseQuestsService, QuestsError
from app.services.desktop_auth_service import DesktopAuthError
from app.services.monitoring.backend import report_server_failure
from app.services.pwa_auth_service import PwaAuthError


class ChestRequest(BaseModel):
    """`day`: the day the chest was earned; for the week, its Monday."""

    model_config = ConfigDict(extra="forbid", strict=True)
    chest: Literal["first", "all", "both", "week"]
    day: date


class FriendRequest(BaseModel):
    """The week with a friend. A friend is named by the reference of their card, never by an id."""

    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal["partners", "offer", "cancel", "accept", "decline", "nudge"]
    person_ref: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    line: Literal["go", "together", "great", "waiting"] | None = None

    @model_validator(mode="after")
    def what_the_action_needs(self):
        if (self.person_ref is not None) != (self.action in ("offer", "accept", "decline")):
            raise ValueError("person_ref names the friend of an offer or an answer")
        if (self.line is not None) != (self.action == "nudge"):
            raise ValueError("line is the text of a reminder")
        return self


def create_course_quests_router(*, session_factory, settings_obj, bot=None):
    router = APIRouter(tags=["course-quests"])

    async def open_chest(session, user, body):
        return await CourseQuestsService(session, settings_obj).open_chest(user, body.chest, body.day), None

    async def with_friend(session, user, body):
        """The answer, and what goes out only after the commit."""
        quests = FriendQuests(session, settings_obj)
        if body.action == "partners":
            return {"ok": True, "people": await quests.partners(user)}, None
        done = await quests.act(user, body.action, person_ref=body.person_ref, line=body.line)
        reminded = done.pop("nudge", None)
        view = await CourseQuestsService(session, settings_obj).view(user)
        return {"ok": True, **done, "quests": view}, reminded and BackgroundTask(
            ring, session_factory, settings_obj, bot, reminded, body.line)

    commands = {"chest": (ChestRequest, open_chest), "friend": (FriendRequest, with_friend)}

    def endpoint(command, surface):
        model, call = commands[command]

        async def handle(request: Request):
            try:
                payload = await _payload(request, model)
                async with session_factory() as session:
                    user = await authenticated_course_user(session, request, surface, settings_obj)
                    result, after = await call(session, user, payload)
                    await session.commit()
                return JSONResponse(result, headers=HEADERS, background=after)
            except (QuestsError, FriendQuestError, FriendsError, _RequestError, PwaAuthError, DesktopAuthError) as exc:
                code = str(getattr(exc, "code", "quests_auth_required")).replace("adaptive_", "quests_")
                return JSONResponse({"ok": False, "error": code},
                                    status_code=getattr(exc, "status_code", 401), headers=HEADERS)
            except Exception:  # no learner data or exception text in telemetry
                report_server_failure("learning_rewards", "server_exception", "v3_quests_" + command)
                return JSONResponse({"ok": False, "error": "quests_unavailable"}, status_code=503, headers=HEADERS)
        return handle

    # Literal registrations keep every real route visible to the source inventory/monitoring guard.
    router.add_api_route("/api/v3/quests/chest", endpoint("chest", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/quests/chest", endpoint("chest", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/android/quests/chest", endpoint("chest", "android"), methods=["POST"])
    router.add_api_route("/api/v3/quests/friend", endpoint("friend", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/quests/friend", endpoint("friend", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/android/quests/friend", endpoint("friend", "android"), methods=["POST"])
    return router
