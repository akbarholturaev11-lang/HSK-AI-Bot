"""Reklama joylari — aynan ikkita, har biri alohida boshqariladi.

Ilgari reklama uch joyda tarqoq edi: mashq sessiyasining boshi/o'rtasi/oxiri,
dars yakuni, va Mini App ochilishi. Ustiga uning "kuniga necha marta" chegarasi
`localStorage` da edi — ya'ni chegara emas, taklif.

Endi ikkita joy bor:

* `lesson_end`    — dars tugagach;
* `screen_center` — ekran markazida, qaysi bo'limda bo'lishidan qat'i nazar.

Va chegara SERVERDA, TELEGRAM AKKAUNTI bo'yicha sanaladi. Ya'ni telefonda
ikkitasini ko'rgan odam desktopda uchinchisini olmaydi. Aynan shu "bitta
boshqaruv, bir nechta qurilma" degani.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.services.account_identity import owner_clause, actual_telegram_id
from app.db.models.course_ad import CourseAdView
from app.repositories.bot_setting_repo import BotSettingRepository
from app.services import course_daily_window
from app.services.course_ad_service import CourseAdService


logger = logging.getLogger(__name__)


AD_PLACEMENTS_KEY = "ad_placements_v1"

PLACEMENT_LESSON_END = "lesson_end"
PLACEMENT_SCREEN_CENTER = "screen_center"
AD_PLACEMENTS = (PLACEMENT_LESSON_END, PLACEMENT_SCREEN_CENTER)
#: O'zi chiqadigan joy EMAS: limit tugaganda o'quvchining o'zi tanlaydigan rolik
#: (app/services/limit_restore.py). Sozlamasi ham, kunlik soni ham alohida.
PLACEMENT_LIMIT_RESTORE = "limit_restore"
CREATIVE_PLACEMENTS = (*AD_PLACEMENTS, PLACEMENT_LIMIT_RESTORE)

AUDIENCE_FREE_ONLY = "free_only"
AUDIENCE_EVERYONE = "everyone"
AUDIENCES = frozenset({AUDIENCE_FREE_ONLY, AUDIENCE_EVERYONE})

MAX_DAILY_CAP = 50
MAX_SKIP_SECONDS = 60

#: Reklama chiqadigan platformalar (NXT-019). `miniapp` — Telegram Mini App,
#: `pwa` — iPhone brauzer ilovasi. Ikkalasi bitta reklama dvigateli va bitta
#: kunlik hisobni bo'lishadi, lekin Admin ularni alohida yoqib-o'chiradi.
CLIENT_MINIAPP = "miniapp"
CLIENT_PWA = "pwa"
CLIENT_ANDROID = "android"
CLIENT_DESKTOP = "desktop"
AD_SCOPE_CLIENTS = {
    "telegram": CLIENT_MINIAPP,
    "pwa": CLIENT_PWA,
    "android": CLIENT_ANDROID,
}
AD_CLIENTS = (*AD_SCOPE_CLIENTS.values(), CLIENT_DESKTOP)
CREATIVE_TARGET_CLIENTS = (CLIENT_MINIAPP, CLIENT_PWA, CLIENT_ANDROID)


def normalize_creative_target_clients(value) -> str | None:
    """Normalize an optional 3-leaf creative platform mask (§6.2.3 / C10).

    - None -> None (inherit placement rule; preserves legacy baseline).
    - "" or [] -> "" (explicit empty set; never serves or accepts views).
    - Non-empty subset of (miniapp, pwa, android) -> canonical comma-separated
      order. Rejects desktop, duplicates, and unknown/new platforms.
    """
    if value is None:
        return None
    if isinstance(value, str):
        if value == "":
            return ""
        raw_items = [item.strip().lower() for item in value.split(",")]
        if any(not item for item in raw_items):
            raise ValueError("invalid_creative_target_clients")
    elif isinstance(value, (list, tuple)):
        if len(value) > len(CREATIVE_TARGET_CLIENTS):
            raise ValueError("invalid_creative_target_clients")
        raw_items = []
        for item in value:
            if not isinstance(item, str):
                raise ValueError("invalid_creative_target_clients")
            cleaned = item.strip().lower()
            if not cleaned:
                raise ValueError("invalid_creative_target_clients")
            raw_items.append(cleaned)
    else:
        raise ValueError("invalid_creative_target_clients")

    if len(raw_items) != len(set(raw_items)):
        raise ValueError("invalid_creative_target_clients")
    if any(item not in CREATIVE_TARGET_CLIENTS for item in raw_items):
        raise ValueError("invalid_creative_target_clients")
    return ",".join(client for client in CREATIVE_TARGET_CLIENTS if client in raw_items)


def creative_target_clients_of(ad) -> tuple[str, ...] | None:
    """Return the creative's explicit 3-leaf mask, or None to inherit placement."""
    raw = getattr(ad, "target_clients", None)
    if raw is None:
        return None
    if not isinstance(raw, str) or raw == "":
        return ()
    tokens = {item.strip().lower() for item in raw.split(",") if item.strip()}
    return tuple(client for client in CREATIVE_TARGET_CLIENTS if client in tokens)


def creative_allows_client(ad, client: str | None) -> bool:
    """Common serve/view per-creative platform gate (§6.2.3 / C10).

    NULL inherits placement eligibility. Explicit empty set ('') never serves.
    Non-NULL masks allow only the selected leaves among miniapp/pwa/android
    (never desktop, missing, or unknown/new platforms).
    """
    targets = creative_target_clients_of(ad)
    if targets is None:
        return True
    if not targets:
        return False
    cleaned = str(client or "").strip().lower()
    return cleaned in targets


def ad_clients_for_scope(
    scopes: list[str] | tuple[str, ...], *, read_only: bool = False,
) -> tuple[str, ...]:
    """Resolve an explicit Admin ad scope to existing client keys.

    Telegram addresses the Mini App ad surface, not Bot chat. Android is
    one leaf; a Play/Direct alias would silently broaden delivery. Desktop
    can be selected for existing reporting only. An empty result matches
    nothing, never the legacy settings default.
    """
    if not isinstance(scopes, (list, tuple)) or len(scopes) > len(AD_SCOPE_CLIENTS) + 2:
        raise ValueError("invalid_ad_platform_scope")
    selected = set()
    for scope in scopes:
        if not isinstance(scope, str):
            raise ValueError("invalid_ad_platform_scope")
        if scope == "all":
            selected.update(AD_SCOPE_CLIENTS.values())
            if read_only:
                selected.add(CLIENT_DESKTOP)
        elif scope in AD_SCOPE_CLIENTS:
            selected.add(AD_SCOPE_CLIENTS[scope])
        elif scope == CLIENT_DESKTOP and read_only:
            selected.add(CLIENT_DESKTOP)
        else:
            raise ValueError("unsupported_ad_platform_scope")
    return tuple(client for client in AD_CLIENTS if client in selected)


#: 2-versiyadan boshlab `pwa` alohida saqlanadi. Undan oldingi qoidalarda
#: PWA `miniapp` nomi ostida ishlagan, shuning uchun eski qoida `miniapp` ni
#: yoqqan bo'lsa, PWA ham yoqilgan deb o'qiladi — saqlangan sozlama jimgina
#: o'zgarib qolmaydi.
SETTINGS_VERSION = 2

#: Standart reklama rejimi: faqat bepul userlar, har bir joyda
#: kuniga ko'pi bilan bittadan (ikkala joyda jami ko'pi bilan 2 ta),
#: yopish tugmasi 5 soniyadan keyin. Saqlangan eski admin qoidalari
#: avtomatik o'zgartirilmaydi.
DEFAULT_SETTINGS = {
    PLACEMENT_LESSON_END: {
        "enabled": True,
        "audience": AUDIENCE_FREE_ONLY,
        "daily_cap": 1,
        "skip_after_seconds": 5,
        "clients": list(AD_CLIENTS),
    },
    PLACEMENT_SCREEN_CENTER: {
        "enabled": True,
        "audience": AUDIENCE_FREE_ONLY,
        "daily_cap": 1,
        "skip_after_seconds": 5,
        "clients": list(AD_CLIENTS),
    },
}


def normalize_placement(value) -> str:
    normalized = str(value or "").strip().lower()
    return normalized if normalized in AD_PLACEMENTS else PLACEMENT_SCREEN_CENTER


def normalize_placements(value) -> str:
    """Vergul bilan ajratilgan to'plamni tozalaydi.

    Bo'sh yoki tanib bo'lmaydigan qiymat `screen_center` ga tushadi — ya'ni
    reklama yo'qolib qolmaydi, lekin dars yakunidagi maxsus joyga ham
    tasodifan tushmaydi.
    """
    raw = str(value or "")
    found = [item.strip().lower() for item in raw.split(",")]
    kept = [item for item in CREATIVE_PLACEMENTS if item in found]
    return ",".join(kept) if kept else PLACEMENT_SCREEN_CENTER


def placements_of(ad) -> list[str]:
    return normalize_placements(getattr(ad, "placements", None)).split(",")


@dataclass(frozen=True)
class PlacementRule:
    enabled: bool
    audience: str
    daily_cap: int
    skip_after_seconds: int
    clients: tuple[str, ...]

    def allows_client(self, client: str) -> bool:
        return not self.clients or str(client or "").strip().lower() in self.clients

    def as_dict(self) -> dict:
        return {
            "enabled": self.enabled,
            "audience": self.audience,
            "daily_cap": self.daily_cap,
            "skip_after_seconds": self.skip_after_seconds,
            "clients": list(self.clients),
        }


@dataclass(frozen=True)
class AdPlacementSettings:
    rules: dict = field(default_factory=dict)
    saved_at: datetime | None = None
    updated_by_telegram_id: int | None = None

    def rule(self, placement: str) -> PlacementRule:
        return self.rules.get(normalize_placement(placement)) or _default_rule(
            normalize_placement(placement)
        )

    def public_payload(self) -> dict:
        return {
            "version": SETTINGS_VERSION,
            "placements": {
                placement: self.rule(placement).as_dict() for placement in AD_PLACEMENTS
            },
            "saved_at": self.saved_at.isoformat() if self.saved_at else None,
            "updated_by_telegram_id": self.updated_by_telegram_id,
        }


def _clean_rule(raw, placement: str, *, legacy: bool = False) -> PlacementRule:
    default = DEFAULT_SETTINGS[placement]
    if not isinstance(raw, dict):
        raw = {}

    audience = str(raw.get("audience") or default["audience"]).strip().lower()
    if audience not in AUDIENCES:
        audience = default["audience"]

    try:
        cap = int(raw.get("daily_cap", default["daily_cap"]))
    except (TypeError, ValueError):
        cap = default["daily_cap"]
    cap = max(0, min(cap, MAX_DAILY_CAP))

    try:
        skip = int(raw.get("skip_after_seconds", default["skip_after_seconds"]))
    except (TypeError, ValueError):
        skip = default["skip_after_seconds"]
    skip = max(0, min(skip, MAX_SKIP_SECONDS))

    clients = raw.get("clients")
    if isinstance(clients, (list, tuple)) and clients:
        cleaned = tuple(str(item).strip().lower() for item in clients if str(item).strip())
        if legacy and CLIENT_MINIAPP in cleaned and CLIENT_PWA not in cleaned:
            cleaned = cleaned + (CLIENT_PWA,)
    else:
        cleaned = tuple(default["clients"])

    return PlacementRule(
        enabled=bool(raw.get("enabled", default["enabled"])),
        audience=audience,
        daily_cap=cap,
        skip_after_seconds=skip,
        clients=cleaned,
    )


def _default_rule(placement: str) -> PlacementRule:
    return _clean_rule(None, placement)


def default_settings() -> AdPlacementSettings:
    return AdPlacementSettings(
        rules={placement: _default_rule(placement) for placement in AD_PLACEMENTS}
    )


def _is_legacy(payload: dict) -> bool:
    try:
        return int(payload.get("version") or 0) < SETTINGS_VERSION
    except (TypeError, ValueError):
        return True


def settings_from_payload(payload) -> AdPlacementSettings:
    if not isinstance(payload, dict):
        return default_settings()
    legacy = _is_legacy(payload)
    raw = payload.get("placements")
    raw = raw if isinstance(raw, dict) else {}
    try:
        updated_by = int(payload.get("updated_by_telegram_id") or 0) or None
    except (TypeError, ValueError):
        updated_by = None
    saved_at = payload.get("saved_at")
    parsed = None
    if saved_at:
        try:
            parsed = datetime.fromisoformat(str(saved_at).replace("Z", "+00:00"))
        except ValueError:
            parsed = None
    return AdPlacementSettings(
        rules={
            placement: _clean_rule(raw.get(placement), placement, legacy=legacy)
            for placement in AD_PLACEMENTS
        },
        saved_at=parsed,
        updated_by_telegram_id=updated_by,
    )


class AdPlacementService:
    def __init__(self, session):
        self.session = session
        self.ads = CourseAdService(session)

    # --- sozlama ----------------------------------------------------------

    async def get_settings(self) -> AdPlacementSettings:
        raw = await BotSettingRepository(self.session).get(AD_PLACEMENTS_KEY)
        if not raw:
            return default_settings()
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            logger.warning("Buzilgan reklama joylari sozlamasi — defaultga qaytamiz")
            return default_settings()
        return settings_from_payload(payload)

    async def save_settings(
        self, payload: dict, *, updated_by_telegram_id: int | None = None
    ) -> AdPlacementSettings:
        if not isinstance(payload, dict):
            raise ValueError("invalid_ad_placements")
        raw = payload.get("placements")
        if not isinstance(raw, dict) or not raw:
            raise ValueError("invalid_ad_placements")
        for placement in raw:
            if placement not in AD_PLACEMENTS:
                raise ValueError("invalid_ad_placements")

        # Eski Admin sahifasi (versiyasiz) yuborgan ro'yxat PWA'ni o'chirib
        # qo'ymasin: u `pwa` haqida hali bilmaydi.
        legacy = _is_legacy(payload)
        settings = AdPlacementSettings(
            rules={
                placement: _clean_rule(raw.get(placement), placement, legacy=legacy)
                for placement in AD_PLACEMENTS
            },
            saved_at=datetime.now(timezone.utc),
            updated_by_telegram_id=int(updated_by_telegram_id or 0) or None,
        )
        await BotSettingRepository(self.session).set(
            AD_PLACEMENTS_KEY,
            json.dumps(
                settings.public_payload(), ensure_ascii=False, separators=(",", ":")
            ),
        )
        return settings

    # --- kunlik hisob -----------------------------------------------------

    async def _offset_minutes(self, user) -> int:
        """O'quvchining vaqt mintaqasi — kun chegarasi shunga qarab olinadi."""
        from app.db.models.course_miniapp_profile import CourseMiniAppProfile

        user_id = getattr(user, "id", None)
        if user_id is None:
            return 0
        result = await self.session.execute(
            select(CourseMiniAppProfile.timezone_offset_minutes).where(
                CourseMiniAppProfile.user_id == int(user_id)
            )
        )
        return course_daily_window.normalize_offset_minutes(
            result.scalar_one_or_none() or 0
        )

    async def used_today(self, user, *, placement: str) -> int:
        """Bugun shu joyda nechta reklama ko'rilgan — QURILMADAN qat'i nazar."""
        placement = normalize_placement(placement)
        offset = await self._offset_minutes(user)
        since = course_daily_window.day_start(offset)
        result = await self.session.execute(
            select(func.count(CourseAdView.id)).where(
                owner_clause(CourseAdView, user),
                CourseAdView.placement == placement,
                CourseAdView.created_at >= since,
            )
        )
        return int(result.scalar_one() or 0)

    async def status(self, user, *, placement: str, client: str = "") -> dict:
        placement = normalize_placement(placement)
        rule = (await self.get_settings()).rule(placement)
        offset = await self._offset_minutes(user)

        if not rule.enabled or not rule.allows_client(client):
            return {
                "enabled": False,
                "limit": rule.daily_cap or None,
                "used": 0,
                "remaining": 0,
                "reset_at": None,
            }

        used = await self.used_today(user, placement=placement)
        limit = rule.daily_cap or None
        return {
            "enabled": True,
            "limit": limit,
            "used": used,
            "remaining": None if limit is None else max(0, limit - used),
            "reset_at": course_daily_window.next_day_reset(offset).isoformat(),
        }

    # --- tanlash ----------------------------------------------------------

    async def list_for_placement(
        self, placement: str, *, language: str | None = None, client: str | None = None
    ) -> list:
        """Shu joyda chiqishi mumkin bo'lgan faol reklamalar.

        `CourseAdService.list_active` ATAYLAB ishlatilmaydi: u eski slot
        filtrini qo'llaydi (tur → joy), bu esa aynan biz ajratayotgan bog'lanish.
        Media tekshiruvi esa saqlanadi — fayli yo'q reklama WebView'da qora
        ekran beradi.
        """
        return await self._playable(normalize_placement(placement), language, client)

    async def videos_for_restore(self, *, language: str | None, client: str) -> list:
        return [ad for ad in await self._playable(PLACEMENT_LIMIT_RESTORE, language, client)
                if CourseAdService.normalize_media_type(ad.media_type) == "video"]

    async def _playable(self, placement: str, language: str | None, client: str | None) -> list:
        from app.db.models.course_ad import CourseAdCreative

        stmt = (
            self.ads._select_without_blob()
            .where(CourseAdCreative.is_active.is_(True))
            .order_by(CourseAdCreative.created_at.asc(), CourseAdCreative.id.asc())
        )
        lang_filter = self.ads._language_filter(
            CourseAdService.normalize_language(language)
        )
        if lang_filter is not None:
            stmt = stmt.where(lang_filter)

        result = await self.session.execute(stmt)
        ads = []
        for ad in result.scalars().all():
            if placement not in placements_of(ad):
                continue
            if client is not None and not creative_allows_client(ad, client):
                continue
            if (await self.ads.ensure_media_available(ad))[0]:
                ads.append(ad)
        return ads

    async def next_ad(
        self,
        user,
        *,
        placement: str,
        client: str = "",
        language: str | None = None,
        lesson_order: int | None = None,
    ) -> dict | None:
        """Shu joyda ko'rsatiladigan reklama, yoki `None`.

        `None` qaytishi — kutilgan holat, xato emas: chegara tugagan, joy
        o'chirilgan, foydalanuvchi obunachi yoki katalog bo'sh.
        """
        placement = normalize_placement(placement)
        rule = (await self.get_settings()).rule(placement)
        if not rule.enabled or not rule.allows_client(client):
            return None

        if rule.audience == AUDIENCE_FREE_ONLY and _has_full_access(user):
            return None

        if rule.daily_cap:
            used = await self.used_today(user, placement=placement)
            if used >= rule.daily_cap:
                return None

        candidates = await self.list_for_placement(
            placement, language=language or getattr(user, "language", None), client=client
        )
        if not candidates:
            return None

        # Dars yakunida ketma-ket bir xil reklama chiqmasin: dars raqami
        # bo'yicha aylanma tanlov (tasodifiy emas — takrorlanadigan bo'lsin).
        index = int(lesson_order or 0) % len(candidates)
        payload = self.ads.payload(
            candidates[index], language=language or getattr(user, "language", None)
        )
        payload["placement"] = placement
        payload["skip_after_seconds"] = rule.skip_after_seconds
        return payload

    async def record_view(
        self,
        user,
        *,
        placement: str,
        ad_id: int,
        watched_seconds: int,
        level: str | None = None,
        lesson_order: int | None = None,
        client: str | None = None,
    ) -> dict:
        """Ko'rsatishni yozadi. Kunlik chegara aynan shu qatorlardan sanaladi.

        `CourseAdService.record_view` ATAYLAB ishlatilmaydi: u placement ni
        eski `start/middle/end` ro'yxati bo'yicha normalizatsiya qiladi va
        `screen_center` ni jimgina `start` ga aylantirib yuborardi — ya'ni
        chegara hech qachon to'lmasdi.

        `client` — so'rovni server tasdiqlagan yo'l (Telegram imzosi, PWA
        sessiyasi yoki Android tokeni). Noma'lum qiymat yozilmaydi: eski
        qatorlar kabi u ham "noma'lum" bo'lib qoladi.
        """
        from app.db.models.course_ad import CourseAdCreative

        placement = normalize_placement(placement)
        cleaned_client = _clean_client(client)
        rule = (await self.get_settings()).rule(placement)
        if not rule.enabled or (
            cleaned_client is not None and not rule.allows_client(cleaned_client)
        ):
            return {"ok": False, "error": "ad_placement_disabled"}

        result = await self.session.execute(
            self.ads._select_without_blob().where(
                CourseAdCreative.id == int(ad_id or 0)
            )
        )
        ad = result.scalar_one_or_none()
        if not ad:
            return {"ok": False, "error": "ad_not_found"}
        if not ad.is_active or not creative_allows_client(ad, cleaned_client):
            return {"ok": False, "error": "ad_not_eligible"}

        required = CourseAdService.normalize_duration(ad.duration_seconds)
        try:
            watched = int(watched_seconds or 0)
        except (TypeError, ValueError):
            watched = 0

        self.session.add(
            CourseAdView(
                ad_id=ad.id,
                user_id=getattr(user, "id", None),
                user_telegram_id=actual_telegram_id(user),
                level=str(level or "hsk1")[:16],
                lesson_order=int(lesson_order or 0),
                placement=placement,
                watched_seconds=watched,
                completed=watched >= required,
                client=_clean_client(client),
                created_at=datetime.now(timezone.utc),
            )
        )
        await self.session.flush()
        return {
            "ok": True,
            "placement": placement,
            "required_seconds": required,
            "watched_seconds": watched,
        }


    async def view_stats(self, *, days: int = 7) -> dict:
        """Oxirgi kunlardagi ko'rsatishlar: joy va platforma bo'yicha.

        Faqat jami sonlar — hech qanday foydalanuvchi ma'lumoti yo'q. Platforma
        yozilmagan (2-versiyadan oldingi) qatorlar `unknown` ga tushadi;
        ular hech qaysi platformaga taxminan qo'shilmaydi.
        """
        days = max(1, min(int(days or 7), 30))
        since = datetime.now(timezone.utc) - timedelta(days=days)
        rows = (
            await self.session.execute(
                select(
                    CourseAdView.placement,
                    CourseAdView.client,
                    func.count(CourseAdView.id),
                    func.count(CourseAdView.id).filter(CourseAdView.completed.is_(True)),
                )
                .where(CourseAdView.created_at >= since)
                .group_by(CourseAdView.placement, CourseAdView.client)
            )
        ).all()
        totals = {
            placement: {client: {"views": 0, "completed": 0} for client in (*AD_CLIENTS, "unknown")}
            for placement in CREATIVE_PLACEMENTS
        }
        for placement, client, views, completed in rows:
            if placement not in totals:
                continue
            key = client if client in AD_CLIENTS else "unknown"
            totals[placement][key]["views"] += int(views or 0)
            totals[placement][key]["completed"] += int(completed or 0)
        return {"days": days, "placements": totals}


def _clean_client(value) -> str | None:
    client = str(value or "").strip().lower()
    return client if client in AD_CLIENTS else None


def _has_full_access(user) -> bool:
    # Kech import: `state` moduli `user_access_state_service` ni tortadi va
    # bu yerda aylanma import bo'lib qolmasligi kerak.
    from app.services.entitlements.state import has_full_access, resolve_state

    return has_full_access(resolve_state(user))
