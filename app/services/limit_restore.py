"""One lesson back for a watched video, once the day's free lessons are gone.

The learner chooses the video in the limit sheet; it never plays by itself.
The video belongs to a Shop product and comes with the Shop's signed catalogue;
an ordinary ad of ours is the second source, when the owner allows it.
The server picks a video that suits this learner, measures the time between the
start and the finish with its own clock and only then gives the lesson. No
suitable video means no button. The owner keeps every number in the admin.
Plan: ``openspec/changes/limit-restore-by-video``.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from app.db.models.bot_setting import BotSetting
from app.db.models.course_ad import CourseAdView
from app.db.models.course_mistake import CourseMistake
from app.db.models.user import User
from app.services import course_daily_window, learner_zone
from app.services.account_identity import actual_telegram_id, owner_clause
from app.services.ad_placement_service import (
    CREATIVE_TARGET_CLIENTS,
    PLACEMENT_LIMIT_RESTORE,
    AdPlacementService,
)
from app.services.course_ad_service import CourseAdService
from app.services.entitlements.state import EntitlementState, resolve_state
from app.services.shop_catalog_snapshot import load_snapshot, origin_of
from app.services.shop_p7 import p7_config, request_country
from app.services.shop_recommendation_policy import (
    SHOP_RECOMMENDATION_POLICY_KEY,
    ShopRecommendationPolicy,
    offer_eligible,
    snapshot_fresh,
)

LIMIT_RESTORE_KEY = "limit_restore_v1"
SOURCE_SHOP, SOURCE_SHOP_THEN_ADS = "shop", "shop_then_ads"
SOURCES = (SOURCE_SHOP, SOURCE_SHOP_THEN_ADS)
REGION_EVERYWHERE = "all"
REGIONS = ("TJ", REGION_EVERYWHERE)  # where Shop videos may be shown
MAX_DAILY_CAP = 5
#: The owner's exception for this video alone (2026-12-24): with no trusted country the
#: phone's time zone may speak. UTC+5 without a city is a zone corrected by its clock;
#: Tajikistan and Uzbekistan share it, so there the interface language decides.
UTC_5 = "UTC+5"
PLACE_OF_ZONE = {"Asia/Dushanbe": "TJ", "Etc/GMT-5": UTC_5}
#: The start and the finish travel over the network; the wait itself may not be shorter.
CLOCK_TOLERANCE = timedelta(seconds=1)
MISTAKE_DAYS = 30
SKILLS_OF = {"word": ("vocabulary",), "grammar": ("grammar",), "character": ("characters", "writing"),
             "pronunciation": ("pronunciation",)}


@dataclass(frozen=True)
class LimitRestoreSettings:
    enabled: bool = False
    daily_cap: int = 1
    clients: tuple[str, ...] = CREATIVE_TARGET_CLIENTS
    source: str = SOURCE_SHOP
    region: str = "TJ"
    saved_at: str | None = None

    @classmethod
    def from_raw(cls, raw: str | None) -> "LimitRestoreSettings":
        """The stored settings; anything malformed is OFF."""
        try:
            data = json.loads(raw) if raw else None
            return cls.from_payload(data, saved_at=data.get("saved_at")) if isinstance(data, dict) else cls()
        except (TypeError, ValueError):
            return cls()

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any], *, saved_at: str | None = None) -> "LimitRestoreSettings":
        clients = payload.get("clients")
        if (type(payload.get("enabled")) is not bool
                or type(payload.get("daily_cap")) is not int or not 1 <= payload["daily_cap"] <= MAX_DAILY_CAP
                or payload.get("source") not in SOURCES or payload.get("region") not in REGIONS
                or not isinstance(clients, (list, tuple)) or not clients or len(set(clients)) != len(clients)
                or set(clients) - set(CREATIVE_TARGET_CLIENTS)):
            raise ValueError("invalid_limit_restore")
        return cls(enabled=payload["enabled"], daily_cap=payload["daily_cap"],
                   clients=tuple(client for client in CREATIVE_TARGET_CLIENTS if client in clients),
                   source=payload["source"], region=payload["region"],
                   saved_at=saved_at if isinstance(saved_at, str) else None)

    def storage_payload(self) -> dict[str, Any]:
        return {"enabled": self.enabled, "daily_cap": self.daily_cap, "clients": list(self.clients),
                "source": self.source, "region": self.region, "saved_at": self.saved_at}


@dataclass(frozen=True)
class Video:
    """What the client plays. ``id`` names the source and the item in it, and goes back as it came."""

    id: str
    media_url: str
    duration_seconds: int
    link_url: str | None = None
    button_text: str | None = None


class RestoreError(Exception):
    def __init__(self, code: str, status_code: int = 409):
        super().__init__(code)
        self.code, self.status_code = code, status_code


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def phone_place(request, settings_obj, *, now: datetime | None = None) -> str | None:
    """The trusted country of the request, else what the phone's time zone says; None is unknown.

    A phone sends its own zone and clock on every host; `learner_zone` alone decides
    whether it keeps a foreign zone under a clock set by hand.
    """
    now, zone = now or datetime.now(timezone.utc), request.headers.get("X-HSK-Time-Zone") or ""
    try:
        offset = int(now.astimezone(ZoneInfo(zone)).utcoffset().total_seconds() // 60)
    except (KeyError, OSError, ValueError):
        offset = None  # not a zone
    fixed = learner_zone.corrected(request, offset, settings_obj, now=now)
    return request_country(request.headers, settings_obj) or PLACE_OF_ZONE.get(
        zone if fixed is None else learner_zone.legacy_zone(fixed // 60))


def fit(tags, *, level: str, weak) -> int:
    """How well a product suits the learner: 0 not at all, 1 the level, 2 a skill they get wrong."""
    levels = {tag for tag in tags if tag.startswith("hsk")}
    if levels and level not in levels:
        return 0
    return 2 if set(tags) & set(weak) else int(bool(levels))


async def _setting(session, key: str) -> str | None:
    return await session.scalar(select(BotSetting.value).where(BotSetting.key == key))


async def get_settings(session) -> LimitRestoreSettings:
    return LimitRestoreSettings.from_raw(await _setting(session, LIMIT_RESTORE_KEY))


async def restored_today(session, user, *, offset_minutes: int) -> int:
    """Lessons already given back in the learner's own day, on every device together."""
    return int(await session.scalar(select(func.count(CourseAdView.id)).where(
        owner_clause(CourseAdView, user),
        CourseAdView.placement == PLACEMENT_LIMIT_RESTORE,
        CourseAdView.completed.is_(True),
        CourseAdView.created_at >= course_daily_window.day_start(offset_minutes),
    )) or 0)


async def _weak_skills(session, user, now: datetime) -> set[str]:
    rows = await session.scalars(select(CourseMistake.category).where(
        CourseMistake.user_id == user.id,
        CourseMistake.last_seen_at >= now - timedelta(days=MISTAKE_DAYS),
    ).distinct())
    return {skill for category in rows for skill in SKILLS_OF.get(category, ())}


async def _shop_videos(session, user, *, origin: str, language: str, now: datetime) -> list[Video]:
    """Videos of products on sale now that suit the learner best, all equally good."""
    snapshot = await load_snapshot(session)
    policy = ShopRecommendationPolicy.from_raw(await _setting(session, SHOP_RECOMMENDATION_POLICY_KEY))
    if not snapshot_fresh(policy, snapshot, now=now):
        return []
    offers = [offer for offer in snapshot.offers if offer.video and offer_eligible(policy, offer)
              and language in offer.video.languages and origin_of(offer.video.url) == origin]
    if not offers:
        return []
    level = str(getattr(user, "level", None) or "hsk1").strip().lower().removeprefix("n")
    weak = await _weak_skills(session, user, now)
    scores = [fit(offer.tags, level=level, weak=weak) for offer in offers]
    # The Shop writes no button text of its own: the client says it in the learner's language.
    return [Video(f"{offer.source}:{offer.product_ref}", offer.video.url, offer.video.duration_seconds, offer.url)
            for offer, score in zip(offers, scores) if score and score == max(scores)]


async def _suitable(session, user, settings_obj, *, client: str, country: str | None, now: datetime) -> list[Video]:
    """Videos this learner may watch for a lesson now; the first one is offered."""
    if resolve_state(user, now=now) not in {EntitlementState.FREE, EntitlementState.EXPIRED}:
        return []
    settings = await get_settings(session)
    if not settings.enabled or client not in settings.clients:
        return []
    service = AdPlacementService(session)
    since = course_daily_window.day_start(await service._offset_minutes(user), now)
    given = [_utc(at) for at in await session.scalars(select(CourseAdView.created_at).where(
        owner_clause(CourseAdView, user), CourseAdView.placement == PLACEMENT_LIMIT_RESTORE,
        CourseAdView.completed.is_(True), CourseAdView.created_at >= now - timedelta(days=MISTAKE_DAYS)))]
    if sum(at >= since for at in given) >= settings.daily_cap:
        return []
    language, videos = CourseAdService.normalize_language(getattr(user, "language", None)), []
    if country == UTC_5:
        country = "TJ" if language == "tj" else None
    bridge = p7_config(settings_obj)  # the Shop's own switch closes its videos too
    if bridge and (settings.region == REGION_EVERYWHERE or country == settings.region):
        videos = await _shop_videos(session, user, origin=bridge.shop_origin, language=language, now=now)
    if not videos and settings.source == SOURCE_SHOP_THEN_ADS:
        ads = [CourseAdService.payload(ad, language=language)
               for ad in await service.videos_for_restore(language=language, client=client)]
        videos = [Video(f"ad:{ad['id']}", ad["media_url"], ad["duration_seconds"], ad["link_url"], ad["button_text"])
                  for ad in ads]
    videos.sort(key=lambda video: video.id)
    turn = len(given) % len(videos) if videos else 0  # every lesson given moves on to the next video
    return videos[turn:] + videos[:turn]


async def offer(session, user, settings_obj, *, client: str, country: str | None,
                now: datetime | None = None) -> dict | None:
    """The video for the limit sheet, or None: then the sheet has no such button."""
    videos = await _suitable(session, user, settings_obj, client=client, country=country,
                             now=now or datetime.now(timezone.utc))
    return asdict(videos[0]) if videos else None


async def start(session, user, settings_obj, *, video_id: str, client: str, country: str | None,
                now: datetime | None = None) -> int:
    """Open one viewing; the server's clock starts here."""
    now = now or datetime.now(timezone.utc)
    videos = await _suitable(session, user, settings_obj, client=client, country=country, now=now)
    video = next((item for item in videos if item.id == video_id), None)
    if video is None:
        raise RestoreError("restore_not_available")
    # A viewing the learner left is started again, not added: rows stay as few as the lessons given.
    view = await session.scalar(select(CourseAdView).where(
        owner_clause(CourseAdView, user), CourseAdView.placement == PLACEMENT_LIMIT_RESTORE,
        CourseAdView.completed.is_(False)).order_by(CourseAdView.id.desc()).limit(1).with_for_update())
    if view is None:
        view = CourseAdView(user_id=user.id, user_telegram_id=actual_telegram_id(user), lesson_order=0,
                            placement=PLACEMENT_LIMIT_RESTORE, completed=False)
        session.add(view)
    source, _, key = video.id.partition(":")
    view.ad_id = int(key) if source == "ad" else None  # a Shop video is no creative of ours
    # Until it is completed, the row keeps the seconds this viewing has to last.
    view.watched_seconds, view.client, view.created_at = video.duration_seconds, client, now
    view.level = str(getattr(user, "level", None) or "hsk1")[:16]
    await session.flush()
    return int(view.id)


async def finish(session, user, *, view_id: int, now: datetime | None = None) -> None:
    """Give the lesson, once for one viewing and never before the video could end."""
    now = now or datetime.now(timezone.utc)
    # The same lock as a lesson start: two phones cannot pass the day's cap together.
    await session.execute(select(User.id).where(User.id == user.id).with_for_update())
    view = await session.scalar(select(CourseAdView).where(
        CourseAdView.id == view_id, owner_clause(CourseAdView, user),
        CourseAdView.placement == PLACEMENT_LIMIT_RESTORE).execution_options(populate_existing=True))
    if view is None:
        raise RestoreError("restore_not_found", 404)
    if view.completed:
        return  # the answer was lost on the way; the lesson was not
    settings = await get_settings(session)
    offset = await AdPlacementService(session)._offset_minutes(user)
    started = _utc(view.created_at)
    if now - started < timedelta(seconds=view.watched_seconds) - CLOCK_TOLERANCE:
        raise RestoreError("restore_too_early")
    if (not settings.enabled or started < course_daily_window.day_start(offset, now)
            or await restored_today(session, user, offset_minutes=offset) >= settings.daily_cap):
        raise RestoreError("restore_not_available")
    view.completed = True
    await session.flush()
