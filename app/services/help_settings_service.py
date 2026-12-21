from __future__ import annotations
from app.bot.generated.bot_i18n import bot_locale_map

from app.services.support_contact_service import get_admin_contact_html


HELP_LANGS = ("tj", "ru", "uz")


HELP_TEXT = bot_locale_map('inline.services.help_settings_service.module.copy1')


def normalize_help_lang(lang: str | None) -> str:
    return lang if lang in HELP_LANGS else "ru"


async def build_help_text(session, lang: str) -> str:
    lang = normalize_help_lang(lang)
    text = HELP_TEXT[lang]
    lines = [text["title"], ""]

    admin_link = await get_admin_contact_html(session, text["admin"])
    lines.append(text["admin_line"].format(admin=admin_link))
    return "\n".join(lines).strip()
