from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.notification_template import NotificationTemplate
from app.services.notification_i18n import notification_message
from app.repositories.bot_setting_repo import BotSettingRepository


# Reminder keys handled by MotivationReminderService.
KEY_OVERTAKEN = "rating_overtaken"
KEY_LESSON_UNFINISHED = "lesson_unfinished"
KEY_D1_RECOVERY = "d1_lesson_recovery"
KEY_DAILY_GOAL = "daily_goal"
KEY_STREAK = "streak_risk"
KEY_SMART_STUDY = "smart_study"

MOTIVATION_KEYS = (
    KEY_OVERTAKEN,
    KEY_LESSON_UNFINISHED,
    KEY_D1_RECOVERY,
    KEY_DAILY_GOAL,
    KEY_STREAK,
)
# D38: Admin edits only templates that still send. The study templates above
# (unfinished lesson, D1 recovery, daily goal, streak) stay known so stored
# inbox rows keep rendering, but Smart is the only study reminder now.
TEMPLATE_KEYS = (KEY_OVERTAKEN, KEY_SMART_STUDY)

# Human-facing metadata for the admin Mini App editor: title, short note and the
# placeholders available for each reminder. Placeholders are filled per-user when
# the reminder is actually sent.
TEMPLATE_META: dict[str, dict] = {
    KEY_SMART_STUDY: {
        "title": notification_message("reminder.meta.smart_study.title", "uz"),
        "note": notification_message("reminder.meta.smart_study.note", "uz"),
        "placeholders": ["{lesson}"],
    },
    KEY_OVERTAKEN: {
        "title": "🥇 Reytingda o'tib ketishdi",
        "note": "Mini App reytingida foydalanuvchini kimdir ortda qoldirsa yuboriladi.",
        "placeholders": ["{name}", "{league}", "{rank}", "{xp_gap}"],
    },
    KEY_LESSON_UNFINISHED: {
        "title": "📚 Dars yakunlanmagan",
        "note": "Kun oxirida bugun dars boshlab, uni tugatmagan foydalanuvchiga yuboriladi.",
        "placeholders": ["{lesson}", "{minutes}"],
    },
    KEY_D1_RECOVERY: {
        "title": "📚 D1 · Birinchi darsga qaytarish",
        "note": "Birinchi darsni boshlab tugatmagan yangi user uchun 50/50 treatment tajribasi.",
        "placeholders": ["{lesson}"],
    },
    KEY_DAILY_GOAL: {
        "title": "⏳ Kunlik maqsad bajarilmadi",
        "note": "Kun oxirida foydalanuvchi bugun hali dars yakunlamagan bo'lsa yuboriladi.",
        "placeholders": ["{minutes}"],
    },
    KEY_STREAK: {
        "title": "🔥 Streak uzilmoqda",
        "note": "Kun oxirida bugun kirmagan, lekin ketma-ket kunlar seriyasi bor foydalanuvchiga yuboriladi.",
        "placeholders": ["{streak}"],
    },
}

# Built-in default texts (the approved samples). Used when the admin has not set
# a custom text for a language, so a misconfiguration can never silence a reminder.
DEFAULT_TEXTS: dict[str, dict[str, str]] = {
    KEY_OVERTAKEN: {
        "uz": (
            "🥇 <b>{name} sizni ortda qoldirdi!</b>\n"
            "Siz <b>{league} ligasida {rank}-o'ringa</b> tushdingiz.\n"
            "Farq atigi <b>{xp_gap} XP</b>. Bitta dars bilan o'rningizni qaytaring 💪"
        ),
        "ru": (
            "🥇 <b>{name} обошёл вас!</b>\n"
            "Вы опустились на <b>{rank}-е место в лиге {league}</b>.\n"
            "Разница всего <b>{xp_gap} XP</b>. Один урок — и вы снова впереди 💪"
        ),
        "tj": (
            "🥇 <b>{name} аз шумо пеш гузашт!</b>\n"
            "Шумо ба <b>ҷои {rank} дар лигаи {league}</b> фаромадед.\n"
            "Фарқ ҳамагӣ <b>{xp_gap} XP</b>. Бо як дарс ҷои худро баргардонед 💪"
        ),
    },
    KEY_LESSON_UNFINISHED: {
        "uz": (
            "📚 <b>{lesson} hali yakunlanmadi</b>\n"
            "Kun tugashiga oz qoldi. Boshlagan darsingizni tugatib qo'ying.\n"
            "Atigi <b>{minutes} daqiqa</b> — dars yopiladi va XP olinadi 🎯"
        ),
        "ru": (
            "📚 <b>{lesson} ещё не завершён</b>\n"
            "День скоро закончится. Завершите начатый урок.\n"
            "Всего <b>{minutes} минут</b> — закройте урок и получите XP 🎯"
        ),
        "tj": (
            "📚 <b>{lesson} ҳанӯз анҷом нашуд</b>\n"
            "Рӯз ба охир мерасад. Дарси оғозкардаатонро анҷом диҳед.\n"
            "Ҳамагӣ <b>{minutes} дақиқа</b> — дарс пӯшида мешавад ва XP мегиред 🎯"
        ),
    },
    KEY_D1_RECOVERY: {
        "uz": (
            "📚 <b>{lesson}ni davom ettiramizmi?</b>\n"
            "Oldingi safar shu darsda to'xtagandingiz. Qaytib, o'rganganlaringizni mustahkamlang."
        ),
        "ru": (
            "📚 <b>{lesson} — продолжим?</b>\n"
            "В прошлый раз вы остановились на этом уроке. Вернитесь, чтобы закрепить изученное."
        ),
        "tj": (
            "📚 <b>{lesson} — идома медиҳем?</b>\n"
            "Дафъаи гузашта дар ҳамин дарс таваққуф кардед. Баргардед, то дониши худро мустаҳкам кунед."
        ),
    },
    KEY_DAILY_GOAL: {
        "uz": (
            "⏳ <b>Bugungi maqsad hali bajarilmadi</b>\n"
            "Kun tugashiga oz qoldi, siz bugun hali dars yakunlamadingiz.\n"
            "Atigi <b>{minutes} daqiqa</b> — kunlik maqsadingizni yoping 🎯"
        ),
        "ru": (
            "⏳ <b>Сегодняшняя цель ещё не выполнена</b>\n"
            "День заканчивается, а урок за сегодня ещё не завершён.\n"
            "Всего <b>{minutes} минут</b> — закройте дневную цель 🎯"
        ),
        "tj": (
            "⏳ <b>Ҳадафи имрӯза ҳанӯз иҷро нашуд</b>\n"
            "Рӯз ба охир мерасад, дарси имрӯза ҳанӯз анҷом нашуд.\n"
            "Ҳамагӣ <b>{minutes} дақиқа</b> — ҳадафи рӯзонаатонро пӯшонед 🎯"
        ),
    },
    KEY_STREAK: {
        "uz": (
            "🔥 <b>{streak} kunlik seriyangiz xavf ostida!</b>\n"
            "Bugun kirmasangiz, ketma-ketlik uziladi va kalendarda kun muzlab qoladi.\n"
            "Bitta kichik dars — seriya saqlanadi 🔥"
        ),
        "ru": (
            "🔥 <b>Серия из {streak} дней под угрозой!</b>\n"
            "Если не зайдёте сегодня, серия прервётся и день пропадёт в календаре.\n"
            "Один маленький урок — и серия сохранится 🔥"
        ),
        "tj": (
            "🔥 <b>Силсилаи {streak}-рӯза дар хатар аст!</b>\n"
            "Агар имрӯз надароед, силсила канда мешавад ва рӯз дар тақвим гум мешавад.\n"
            "Як дарси хурд — силсила нигоҳ дошта мешавад 🔥"
        ),
    },
}

# Telegram limits: caption (with media) max 1024, plain message max 4096.
CAPTION_MAX = 1024
TEXT_MAX = 4096


def default_text(key: str, lang: str) -> str:
    texts = DEFAULT_TEXTS.get(key, {})
    fallback = texts.get(lang) or texts.get("ru") or ""
    return notification_message("reminder.default." + key, lang, fallback)


class NotificationTemplateService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def is_enabled(self, key: str, *, authorize: bool = False) -> bool:
        """Fresh permission read; absent templates retain their enabled default."""
        if authorize:
            await BotSettingRepository(self.session).lock_key("notification_template:" + key, shared=True)
        enabled = await self.session.scalar(
            select(NotificationTemplate.enabled).where(NotificationTemplate.key == key))
        return True if enabled is None else bool(enabled)

    async def _get_row(self, key: str, *, lock: bool = False) -> NotificationTemplate | None:
        query=select(NotificationTemplate).where(NotificationTemplate.key==key).execution_options(populate_existing=True)
        return (
            await self.session.execute(
                query.with_for_update() if lock else query
            )
        ).scalar_one_or_none()

    async def _get_or_create(self, key: str) -> NotificationTemplate:
        await BotSettingRepository(self.session).lock_key('notification_template:'+key)
        row = await self._get_row(key,lock=True)
        if row is None:
            row = NotificationTemplate(key=key, enabled=True, media_type="none")
            self.session.add(row)
            await self.session.flush()
        return row

    async def list_for_admin(self) -> list[dict]:
        """Return the motivation templates merged with defaults for the admin editor."""
        rows = {
            row.key: row
            for row in (
                await self.session.execute(select(NotificationTemplate))
            ).scalars()
        }
        result = []
        for key in TEMPLATE_KEYS:
            row = rows.get(key)
            meta = TEMPLATE_META[key]
            result.append(
                {
                    "key": key,
                    "title": meta["title"],
                    "note": meta["note"],
                    "placeholders": meta["placeholders"],
                    "enabled": bool(row.enabled) if row else True,
                    "text_uz": (row.text_uz if row else "") or "",
                    "text_ru": (row.text_ru if row else "") or "",
                    "text_tj": (row.text_tj if row else "") or "",
                    "default_uz": default_text(key, "uz"),
                    "default_ru": default_text(key, "ru"),
                    "default_tj": default_text(key, "tj"),
                    "media_type": (row.media_type if row else "none") or "none",
                    "media_url": (
                        f"/uploads/notifications/{row.media_path}"
                        if row and row.media_path
                        else None
                    ),
                    "caption_max": CAPTION_MAX,
                    "text_max": TEXT_MAX,
                }
            )
        return result

    async def resolve(self, key: str, lang: str) -> dict | None:
        """Resolve text + media for sending. Returns None when disabled."""
        row = await self._get_row(key)
        if row is not None and not row.enabled:
            return None
        lang = lang if lang in ("uz", "ru", "tj") else "ru"
        custom = ""
        media_type = "none"
        media_path = None
        if row is not None:
            custom = getattr(row, f"text_{lang}", "") or ""
            media_type = row.media_type or "none"
            media_path = row.media_path
        text = custom.strip() or default_text(key, lang)
        return {"text": text, "media_type": media_type, "media_path": media_path,
                "custom": bool(custom.strip())}

    async def update_text(
        self,
        key: str,
        *,
        text_uz: str,
        text_ru: str,
        text_tj: str,
        enabled: bool,
        updated_by: int | None,
    ) -> NotificationTemplate:
        row = await self._get_or_create(key)
        row.text_uz = (text_uz or "").strip() or None
        row.text_ru = (text_ru or "").strip() or None
        row.text_tj = (text_tj or "").strip() or None
        row.enabled = bool(enabled)
        row.updated_by = updated_by
        row.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return row

    async def set_media(self, key: str, *, media_type: str, media_path: str | None) -> NotificationTemplate:
        row = await self._get_or_create(key)
        row.media_type = media_type if media_type in ("photo", "video") else "none"
        row.media_path = media_path
        row.updated_at = datetime.now(timezone.utc)
        await self.session.flush()
        return row

    async def clear_media(self, key: str) -> NotificationTemplate:
        return await self.set_media(key, media_type="none", media_path=None)
