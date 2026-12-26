"""One record per opened Practice section (quests hub, Stage 1).

An opening says which section a learner reached and from where. It is not a
start, an answer or a study result, and it must not move an existing number:

* the platform is the verified route's and lives in ``source``. A final
  ``client`` payload key would make an opened list look like fresh learning
  (``pwa_analytics_freshness.learning_predicates``);
* no ``session_id``: session length is measured over every row of a session;
* the event is passive, because the app open already refreshed the learner.
"""
from __future__ import annotations

import re
from typing import Any

from app.services.course_miniapp_analytics_service import AnalyticsClient, CourseMiniAppAnalyticsService

EVENT_NAME = "practice_section_opened"
SECTIONS = ("hub", "dictionary", "phrases", "recognition", "pronunciation",
            "memorize", "tests", "mistakes", "voice",
            # Not Practice, but the same question: who opens Quests, Friends and Lenta at all.
            "quests", "friends", "stories")
# AI Voice is its own tab until Trenirovka gives it a card (the Admin reader sees that from an opening
# with the entry "hub"), memorize has no card and the last three are elsewhere, so a share of Practice
# visitors would always read 0 % for them.
HUB_CARDS = frozenset({"dictionary", "phrases", "recognition", "pronunciation", "tests", "mistakes"})
ENTRIES = ("tab", "hub", "course", "profile", "link", "other")
SOURCES: dict[str, str] = {
    "telegram": "practice_telegram",
    "iphone_pwa": "practice_iphone_pwa",
    "android": "practice_android",
}
_OPENING_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")


async def record_practice_open(session, *, user, client: AnalyticsClient, section: Any,
                               entry: Any, opening_id: Any) -> dict:
    """Store one opening. Only the route's client and the verified user are
    trusted; an unknown section, entry or id is refused, never stored."""
    if (user is None or section not in SECTIONS or entry not in ENTRIES
            or not isinstance(opening_id, str) or not _OPENING_ID.fullmatch(opening_id)):
        return {"ok": False, "error": "practice_open_invalid"}
    return await CourseMiniAppAnalyticsService(session).record_server_event(
        event_name=EVENT_NAME, user_id=user.id, telegram_id=user.telegram_id,
        source=SOURCES[client], level=user.level, dedupe_key=opening_id,
        # `section` stays the first key: the Admin reader matches this prefix.
        payload={"section": section, "entry": entry},
    )
