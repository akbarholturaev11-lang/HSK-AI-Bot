"""Course friends on the three learner surfaces; every answer is private/no-store."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.course_adaptive import HEADERS, _RequestError, _payload, authenticated_course_user
from app.services.course_friends_service import CourseFriendsService, FriendsError
from app.services.desktop_auth_service import DesktopAuthError
from app.services.monitoring.backend import report_server_failure
from app.services.pwa_auth_service import PwaAuthError


class OverviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class PersonRequest(BaseModel):
    """Another learner, by the reference in a rating row or by an invite code; never by an id."""

    model_config = ConfigDict(extra="forbid", strict=True)
    person_ref: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    code: str | None = Field(default=None, pattern=r"^[A-Za-z0-9]{4,32}$")

    @model_validator(mode="after")
    def one_person(self):
        if (self.person_ref is None) == (self.code is None):
            raise ValueError("exactly one of person_ref and code is required")
        return self


class ActionRequest(PersonRequest):
    action: Literal["add", "remove", "block", "unblock"]


class SettingsRequest(BaseModel):
    """One of the learner's own settings: a switch, or the birth year the age rule asks for once."""

    model_config = ConfigDict(extra="forbid", strict=True)
    friends_on: bool | None = None
    quests_on: bool | None = None
    reminders_on: bool | None = None
    birth_year: int | None = Field(default=None, ge=1900, le=2100)

    @model_validator(mode="after")
    def one_setting(self):
        if len(self.model_dump(exclude_none=True)) != 1:
            raise ValueError("exactly one setting is required")
        return self


def _change_setting(service, user, body):
    if body["birth_year"] is not None:
        return service.tell_birth_year(user, body["birth_year"])
    if body["friends_on"] is not None:
        return service.set_friends_on(user, body["friends_on"])
    return service.set_quest_switch(user, quests_on=body["quests_on"], reminders_on=body["reminders_on"])


def create_course_friends_router(*, session_factory, settings_obj, service_factory=None):
    router = APIRouter(tags=["course-friends"])
    make_service = service_factory or (lambda session: CourseFriendsService(session, settings_obj))
    # command -> (body, call, whether it may write)
    commands = {
        "overview": (OverviewRequest, lambda service, user, body: service.overview(user), True),
        "person": (PersonRequest, lambda service, user, body: service.person(user, **body), False),
        "action": (ActionRequest, lambda service, user, body: service.action(user, **body), True),
        "settings": (SettingsRequest, _change_setting, True),
    }

    def endpoint(command, surface):
        model, call, writes = commands[command]

        async def handle(request: Request):
            try:
                payload = await _payload(request, model)
                async with session_factory() as session:
                    user = await authenticated_course_user(session, request, surface, settings_obj)
                    result = await call(make_service(session), user, payload.model_dump())
                    if writes:
                        await session.commit()
                return JSONResponse(result, headers=HEADERS)
            except (FriendsError, _RequestError, PwaAuthError, DesktopAuthError) as exc:
                code = str(getattr(exc, "code", "friends_auth_required")).replace("adaptive_", "friends_")
                return JSONResponse({"ok": False, "error": code},
                                    status_code=getattr(exc, "status_code", 401), headers=HEADERS)
            except Exception:  # no name, reference, code or exception text in telemetry
                report_server_failure("friends", "server_exception", "v3_friends_" + command)
                return JSONResponse({"ok": False, "error": "friends_unavailable"}, status_code=503, headers=HEADERS)
        return handle

    # Literal registrations keep every real route visible to the existing
    # source inventory/monitoring guard, as well as FastAPI at runtime.
    router.add_api_route("/api/v3/friends/overview", endpoint("overview", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/friends/person", endpoint("person", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/friends/action", endpoint("action", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/friends/settings", endpoint("settings", "telegram"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/friends/overview", endpoint("overview", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/friends/person", endpoint("person", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/friends/action", endpoint("action", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/pwa/friends/settings", endpoint("settings", "iphone_pwa"), methods=["POST"])
    router.add_api_route("/api/v3/android/friends/overview", endpoint("overview", "android"), methods=["POST"])
    router.add_api_route("/api/v3/android/friends/person", endpoint("person", "android"), methods=["POST"])
    router.add_api_route("/api/v3/android/friends/action", endpoint("action", "android"), methods=["POST"])
    router.add_api_route("/api/v3/android/friends/settings", endpoint("settings", "android"), methods=["POST"])
    return router
