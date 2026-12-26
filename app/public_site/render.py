"""HTML rendering with escaped copy and a single canonical URL inventory."""
import json
import re
from functools import lru_cache
from pathlib import Path
from datetime import date
from html import escape
from urllib.parse import urlencode, urlsplit

from app.public_site.content import (
    DOWNLOAD_CTA,
    DOWNLOAD_PAGES,
    DOWNLOAD_PATH,
    GOOGLE_SIGNIN_PRIVACY_PAGES,
    HOME_PATHS,
    HSK_SAMPLE_TITLES,
    NAV_LABELS,
    PAGE_PATHS,
    PAGE_TRANSLATIONS,
    PAGES,
    RELATED_LINKS,
    REFERENCE_PAGES,
    REFERENCE_LINK_LABELS,
    NEWS_LABELS,
    NEWS_PATHS,
    SITE_DESIGN,
)

from app.services.course_sales_preview import public_sales_preview

BOT_URL = "https://t.me/darsi_chini_bot"
SUPPORT_URL = "https://t.me/hskai_support_bot"
NEWS_URL = "https://t.me/hskaiapp"
OFFICIAL_SOCIAL_LINKS = (
    ("Instagram RU", "https://www.instagram.com/hskai.app"),
    ("Instagram TJ", "https://instagram.com/hskai.tj"),
    ("TikTok RU", "https://www.tiktok.com/@hskai.app"),
    ("TikTok TJ", "https://tiktok.com/@hskai.tj"),
    ("YouTube RU", "https://youtube.com/@hskai_app"),
    ("YouTube TJ", "https://youtube.com/@hskai-tj"),
    ("Facebook", "https://facebook.com/1159152280609531"),
    ("Telegram News", NEWS_URL),
)
ATTRIBUTION_KEYS = ("source", "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content")
LANGUAGE_NAMES = {"tg": "Тоҷикӣ", "ru": "Русский", "uz": "O‘zbekcha"}
SOURCE_LABELS = {"tg": "Манбаъ", "ru": "Источник", "uz": "Manba"}
# Addresses and ?lang= say "tj" where the HTML language is "tg".
LANGUAGE_CODES = {"tg": "tj", "ru": "ru", "uz": "uz"}
# The default legal notice and legacy explicit Russian URL have identical copy.
GOOGLE_SIGNIN_RU_CANONICAL = "/privacy/google-sign-in/"
GOOGLE_SIGNIN_RU_ALIAS = "/privacy/google-sign-in/ru/"
# The root is Russian, so /ru/ shows the same copy. The language links need it.
HOME_RU_CANONICAL = "/"
HOME_RU_ALIAS = "/ru/"
# Search-friendly real variants of the same brand, in preference order.
# The site's primary name remains HSK AI, with a single canonical root.
BRAND_ALTERNATE_NAMES = ("HSKAI", "HSK-AI", "HSK Ai", "HSK AI App", "hskai.app")


def canonical_path(path):
    """The one address search engines should keep for a page."""
    return HOME_RU_CANONICAL if path == HOME_RU_ALIAS else path


def translated_path(path, lang):
    page = PAGES.get(path) or REFERENCE_PAGES.get(path, {})
    group = page.get("translation_group")
    alternates = page.get("alternates") or PAGE_TRANSLATIONS.get(group, {})
    return alternates.get(lang, HOME_PATHS.get(lang, "/"))


def public_origin(settings_obj):
    # Never trust Host or forwarded headers for canonical URLs or submissions.
    explicit = getattr(settings_obj, "PUBLIC_SITE_URL", "").strip()
    value = explicit or getattr(settings_obj, "MINI_APP_BASE_URL", "")
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or (explicit and (parsed.path not in ("", "/") or parsed.query or parsed.fragment))):
        raise ValueError("PUBLIC_SITE_URL must be an HTTPS origin without credentials, path or query")
    # The legacy Railway host still serves the bot and API, but public SEO URLs
    # have permanently moved to hskai.app. Never publish Railway canonicals
    # when PUBLIC_SITE_URL is unset or accidentally retains the old origin.
    if parsed.hostname == "telegram-chinese-bot-production.up.railway.app":
        return "https://hskai.app"
    return f"https://{parsed.netloc}"


def attribution(params):
    # Only campaign labels; never serialize arbitrary queries, referrers or initData.
    return {key: re.sub(r"[^\w .:+-]", "", str(params.get(key, "")))[:80]
            for key in ATTRIBUTION_KEYS if params.get(key)}


def with_attribution(path, tags):
    return path + ("?" + urlencode(tags) if tags else "")


def download_link(lang, tags=None):
    """The reader's own download page; Russian lives at /download itself."""
    page = {"lang": "ru"} if lang == "ru" else {}
    return with_attribution(DOWNLOAD_PAGES[lang]["path"], {**page, **(tags or {})})


def official_footer_links(lang, path=None, tags=None):
    """Crawler-readable official HSK AI channels, support and legal links."""
    labels = {
        "tg": ("Шабакаҳои расмӣ", "Дастгирӣ ва маълумот", "Дастгирии HSK AI", "Барномаи iPhone PWA"),
        "ru": ("Официальные соцсети", "Поддержка и документы", "Поддержка HSK AI", "Приложение для iPhone"),
        "uz": ("Rasmiy ijtimoiy tarmoqlar", "Yordam va hujjatlar", "HSK AI qo‘llab-quvvatlash", "iPhone PWA ilovasi"),
    }[lang]
    socials = "".join(
        f'<a href="{escape(url, quote=True)}" rel="noopener noreferrer">{escape(label)}</a>'
        for label, url in OFFICIAL_SOCIAL_LINKS
    )
    legal_labels = {
        "tg": ("Нест кардани ҳисоб", "Амният", "Махфияти вуруд бо Google"),
        "ru": ("Удаление аккаунта", "Безопасность", "Конфиденциальность Google Входа"),
        "uz": ("Akkauntni o‘chirish", "Xavfsizlik", "Google orqali kirish maxfiyligi"),
    }[lang]
    google_privacy = {
        "tg": "/privacy/google-sign-in/tj/",
        "ru": GOOGLE_SIGNIN_RU_CANONICAL,
        "uz": "/privacy/google-sign-in/uz/",
    }[lang]
    help_links = (
        (labels[2], SUPPORT_URL), ("Telegram Bot", BOT_URL),
        (labels[3], "/iphone-pwa"), ("Privacy Policy", "/privacy"),
        (legal_labels[1], "/privacy#security"),
        (legal_labels[0], "/account-deletion"),
        (legal_labels[2], google_privacy),
        ("Terms of Use", "/terms"),
    )
    help_links += ((REFERENCE_LINK_LABELS[lang], "/knowledge/"), (NEWS_LABELS[lang][0], NEWS_PATHS[lang]))
    if path:
        help_links = tuple((label, dest) for label, dest in help_links
                           if dest not in ("/privacy", "/terms", NEWS_PATHS[lang], BOT_URL))
        help_links += (("Release notes (English)", "/release-notes/"),
                       ("Trial / Pro", PAGE_PATHS["guide-subscription"][lang]),
                       ("FAQ", PAGE_PATHS["guide-faq"][lang]),
                       (PAGES[PAGE_PATHS["learn-chinese"][lang]]["h1"], PAGE_PATHS["learn-chinese"][lang]))
    help_html = "".join(
        f'<a href="{escape(url, quote=True)}" rel="noopener noreferrer">{escape(label)}</a>'
        for label, url in help_links
    )
    if path:
        bot = (with_attribution("/go/telegram", {"page": path, **(tags or {})})
               if path in PAGES else BOT_URL)
        help_html += f'<a class="cta" href="{escape(bot)}">Telegram Bot</a>'
        return (f'<details><summary>{escape(labels[1])} · {escape(labels[0])}</summary>'
                f'<nav class="official-footer-links" aria-label="{escape(labels[1])}"><div>{help_html}{socials}</div></nav></details>')
    return (
        '<nav class="official-footer-links" aria-label="HSK AI official links">'
        f'<section><h2>{escape(labels[0])}</h2><div>{socials}</div></section>'
        f'<section class="legal-utility"><h2>{escape(labels[1])}</h2><div>{help_html}</div></section>'
        '</nav>'
    )


def structured_data(path, origin):
    page = PAGES[path] if path in PAGES else REFERENCE_PAGES[path]
    graph = [
        {"@type": "Organization", "@id": origin + "/#organization", "name": "HSK AI",
         "alternateName": list(BRAND_ALTERNATE_NAMES),
         "url": origin + "/", "logo": origin + "/public-assets/logo.png",
         "sameAs": [BOT_URL, *(url for _, url in OFFICIAL_SOCIAL_LINKS)],
         "contactPoint": [{"@type": "ContactPoint", "contactType": "customer support",
                           "url": SUPPORT_URL, "email": "hskaiapp@gmail.com",
                           "availableLanguage": ["Tajik", "Russian", "Uzbek"]}]},
        {"@type": "WebSite", "@id": origin + "/#website", "name": "HSK AI",
         "alternateName": list(BRAND_ALTERNATE_NAMES),
         "url": origin + "/",
         "inLanguage": ["ru", "tg", "uz"], "publisher": {"@id": origin + "/#organization"}},
        {"@type": "SoftwareApplication", "@id": origin + "/#application", "name": "HSK AI",
         "alternateName": list(BRAND_ALTERNATE_NAMES[:-1]),
         "applicationCategory": "EducationalApplication", "operatingSystem": ["Android", "macOS", "Windows", "Telegram Mini App", "iOS (PWA)"],
         "url": origin + "/", "installUrl": origin + DOWNLOAD_PATH, "inLanguage": ["ru", "tg", "uz"],
         "description": PAGES["/"]["intro"], "publisher": {"@id": origin + "/#organization"}},
        {"@type": "WebPage", "@id": origin + canonical_path(path) + "#page", "url": origin + canonical_path(path),
         "name": page["title"], "description": page["description"], "inLanguage": page["lang"],
         "isPartOf": {"@id": origin + "/#website"}, "about": {"@id": origin + "/#application"}},
    ]
    if page.get("translation_group") == "hsk":
        for level in range(1, 5):
            graph.append({"@type": "Course", "@id": origin + path + f"#hsk{level}",
                          "name": f"HSK {level}", "url": origin + path + f"#hsk{level}",
                          "description": page["sections"][level - 1][1],
                          "inLanguage": ["tg", "ru", "uz"],
                          "provider": {"@id": origin + "/#organization"}})
    if page.get("translation_group") == "guide-faq":
        graph.append({
            "@type": "FAQPage", "@id": origin + path + "#faq",
            "mainEntity": [
                {"@type": "Question", "name": title,
                 "acceptedAnswer": {"@type": "Answer", "text": body}}
                for title, body in page["sections"]
            ],
        })
    return {"@context": "https://schema.org", "@graph": graph}


@lru_cache(maxsize=1)
def course_words():
    """HSK 3.0 words of the course, by hanzi; the file is public already."""
    raw = (Path(__file__).resolve().parents[1] / "static/course_v3_data/hsk30-words.js").read_text(encoding="utf-8")
    return {word["h"]: word for word in json.loads(raw[raw.index("["):raw.rindex("]") + 1])}


def article_table(rows, header, lang):
    """A string names course words; otherwise the rows are written in full."""
    if isinstance(rows, str):
        words = (course_words()[hanzi] for hanzi in rows.split())
        # The first Uzbek course words were typed with a straight apostrophe.
        rows = [(word["h"], word["p"], re.sub("(?<=[oOgG])'", "‘", word["m"][LANGUAGE_CODES[lang]]))
                for word in words]

    def cell(text, tag="td"):
        chinese = ' lang="zh-Hans"' if re.search("[\u4e00-\u9fff]", text) else ""
        return f'<{tag}{chinese}>{escape(text)}</{tag.split()[0]}>'

    head = "<thead><tr>" + "".join(cell(title, 'th scope="col"') for title in header) + "</tr></thead>" if header else ""
    return f"<table>{head}<tbody>" + "".join(
        "<tr>" + cell(first, 'th scope="row"') + "".join(map(cell, rest)) + "</tr>" for first, *rest in rows
    ) + "</tbody></table>"


def article_section(anchor, lang, title, body, rows=(), header=(), extra=""):
    return (f'<section class="content-card" id="{anchor}"><h2>{escape(title)}</h2>'
            + (f"<p>{escape(body)}</p>" if body else "")
            + (article_table(rows, header, lang) if rows else "") + extra + "</section>")


def render_hsk_public_sample(lang):
    """Render only the fixed public marketing projection, not full course data."""
    preview = public_sales_preview()
    if preview is None:
        return ""
    locale = "tj" if lang == "tg" else lang
    rows = "".join(
        f'<li><span lang="zh-Hans">{escape(item["zh"])}</span> — '
        f'{escape(item["pinyin"])} — {escape(item["translation"][locale])}</li>'
        for item in preview["outcome"]["can_do"]
    )
    return f'<h3>{escape(HSK_SAMPLE_TITLES[lang])}</h3><ul>{rows}</ul>'


def platform_actions(lang, tags):
    copy = SITE_DESIGN[lang]
    return '<div class="platform-actions">' + ''.join(
        f'<a data-site-nav="download" class="install-link" href="{escape(download_link(lang, {"platform": platform, **tags}), quote=True)}"><svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="5" y="2" width="14" height="20" rx="3"/><path d="M10 18h4"/></svg>{escape(copy[platform])}</a>'
        for platform in ("android", "ios")
    ) + '</div>'


def product_media(lang, slot):
    """Only genuine reviewed local recordings; absent assets never become fake UI."""
    copy = SITE_DESIGN[lang]
    stem = f"product-{lang}-{slot}"
    root = Path(__file__).resolve().parents[1] / "static/assets/site-preview"
    if not (root / (stem + ".webp")).is_file():
        return f'<figure class="product-proof media-unavailable" data-media-slot="{slot}"><p>{escape(copy["media_fallback"])}</p></figure>'
    if slot != "hero" or not (root / (stem + ".mp4")).is_file():
        return (f'<figure class="product-proof" data-media-slot="{slot}">'
                f'<img width="390" height="844" loading="lazy" src="/public-assets/{stem}.webp?v=3" alt=""></figure>')
    return (
        f'<figure class="product-proof" data-media-slot="{slot}">'
        f'<video width="390" height="844" poster="/public-assets/{stem}.webp?v=3" preload="none" muted playsinline disablepictureinpicture '
        f'loop data-product-video data-src="/public-assets/{stem}.mp4?v=3" aria-label="{escape(copy["proofs"][1][0])}">'
        f'<a href="/public-assets/{stem}.mp4?v=3">{escape(copy["play"])}</a></video>'
        f'<noscript><a href="/public-assets/{stem}.mp4?v=3">{escape(copy["play"])}</a></noscript>'
        '</figure>'
    )


def design_footer(lang, tags, path):
    copy = SITE_DESIGN[lang]
    learning = ((PAGE_PATHS["hsk"][lang], NAV_LABELS[lang]["courses"]),
                (PAGE_PATHS["ai-teacher"][lang], PAGES[PAGE_PATHS["ai-teacher"][lang]]["h1"]),
                (NEWS_PATHS[lang], NEWS_LABELS[lang][0]))
    info = ((PAGE_PATHS["guide"][lang], NAV_LABELS[lang]["guide"]),
            ("/privacy", "Privacy Policy"), ("/terms", "Terms of Use"))
    def links(rows):
        return ''.join(f'<a href="{escape(with_attribution(dest, tags), quote=True)}">{escape(label)}</a>' for dest, label in rows)
    languages = ''.join(f'<a data-site-lang="{code}" lang="{code}" href="{escape(with_attribution(translated_path(path, code), tags), quote=True)}">{escape(label)}</a>' for code, label in LANGUAGE_NAMES.items())
    # Keep the existing official channels and legal/support destinations available.
    return (f'<footer class="site-footer"><div class="footer-main"><a class="footer-brand" href="/">HSK AI</a>'
            f'<nav aria-label="{escape(copy["learning"])}"><h2>{escape(copy["learning"])}</h2>{links(learning)}</nav>'
            f'<nav aria-label="{escape(copy["information"])}"><h2>{escape(copy["information"])}</h2>{links(info)}</nav></div>'
            f'<div class="footer-languages">{languages}<span>© {date.today().year} HSK AI</span></div>{official_footer_links(lang, path, tags)}</footer>')


def design_header(path, lang, tags):
    esc = escape
    page = PAGES.get(path) or REFERENCE_PAGES[path]
    labels = NAV_LABELS[lang]
    nav_paths = (
        ("courses", PAGE_PATHS["hsk"].get(lang, "/tj/hsk/")),
        ("features", PAGE_PATHS["guide-features"].get(lang, "/tj/guide/features/")),
        ("guide", PAGE_PATHS["guide"].get(lang, "/tj/guide/")),
        ("download", download_link(lang, tags)),
    )
    active_nav = (
        "courses" if page.get("translation_group") == "hsk"
        else "features" if page.get("translation_group") == "guide-features"
        else "guide" if str(page.get("translation_group", "")).startswith("guide")
        else None
    )
    aria_current = ' aria-current="page"'
    nav_items = "".join(
        f'<a data-site-nav="{key}" href="{esc(dest if key == "download" else with_attribution(dest, tags))}"'
        f'{aria_current if key == active_nav else ""}>'
        f'{esc(labels[key])}</a>'
        for key, dest in nav_paths
    )
    nav = "".join(
        f'<a data-site-lang="{code}" lang="{code}" href="{esc(with_attribution(translated_path(path, code), tags))}"'
        f'{aria_current if code == lang else ""}>{label}</a>'
        for code, label in LANGUAGE_NAMES.items()
    )
    nav_aria = {"tg": "Паймоиши асосӣ", "ru": "Основная навигация", "uz": "Asosiy navigatsiya"}[lang]
    mobile_nav = f'<details class="mobile-nav"><summary aria-label="{esc(labels["more"])}" title="{esc(labels["more"])}"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4 6h16M4 12h16M4 18h16"/></svg></summary><nav class="mobile-nav-links" aria-label="{nav_aria}">{nav_items}</nav></details>'
    language_menu_label = {"tg": "Интихоби забон", "ru": "Выбрать язык", "uz": "Tilni tanlash"}[lang]
    # Desktop only: the browser app's sign-in window, where a new learner also opens an account.
    start_url = with_attribution("/iphone-pwa", {"login": "1", "lang": "tj" if lang == "tg" else lang, **tags})
    start = f'<a class="start-link" data-site-nav="start" href="{esc(start_url)}">{esc(labels["start"])}</a>'
    return f'''<a class="skip-link" href="#main-content">{esc(labels["skip"])}</a><header class="site-header"><a data-site-nav="home" class="brand" href="{esc(with_attribution(HOME_PATHS[lang], tags))}"><img src="/public-assets/logo.png" width="42" height="42" alt="">HSK AI</a>
<nav class="main-nav" aria-label="{nav_aria}">{nav_items}</nav><details class="language-switch"><summary aria-label="{esc(language_menu_label)}" title="{esc(language_menu_label)}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c-5 5-5 13 0 18M12 3c5 5 5 13 0 18"/></svg><span>{esc(LANGUAGE_NAMES[lang])}</span></summary><div class="language-menu">{nav}</div></details>{start}{mobile_nav}</header>'''


def render_page(path, settings_obj, tags=None):
    tags = tags or {}
    page = PAGES[path]
    lang = page["lang"]
    origin = public_origin(settings_obj)
    canonical = origin + canonical_path(path)
    esc = escape
    group = page.get("translation_group")
    alternates = PAGE_TRANSLATIONS.get(group, {lang: path})
    hreflang = "".join(f'<link rel="alternate" hreflang="{code}" href="{esc(origin + canonical_path(dest))}">'
                       for code, dest in alternates.items())
    verification = ""
    for field, name in (("GOOGLE_SITE_VERIFICATION", "google-site-verification"),
                        ("BING_SITE_VERIFICATION", "msvalidate.01")):
        token = getattr(settings_obj, field, "").strip()
        if token:
            verification += f'<meta name="{name}" content="{esc(token)}">'
    header_html = design_header(path, lang, tags)
    hsk_sample = render_hsk_public_sample(lang) if group == "hsk" else ""
    sections = "".join(
        article_section(f"hsk{i}" if group == "hsk" and i < 5 else f"section{i}", lang, *section,
                        extra=hsk_sample if i == 1 else "")
        for i, section in enumerate(page["sections"], 1))
    related = RELATED_LINKS.get(page.get("content_group"), {}).get(lang, ())
    copy = SITE_DESIGN[lang]
    download_url = download_link(lang, tags)
    download = f'<a data-site-nav="download" class="install-link" href="{esc(download_url)}">{esc(DOWNLOAD_CTA[lang])}</a>'
    if path in HOME_PATHS.values():
        body_kind = "home-page"
        proofs = ''.join(
            f'<section class="proof-section proof-{slot}"><div class="proof-copy"><h2>{esc(title)}</h2><p>{esc(text)}</p></div>{product_media(lang, slot)}</section>'
            for slot, (title, text) in zip(("path", "lesson", "ai"), copy["proofs"])
        )
        main_html = (f'<section class="home-hero"><div class="hero-copy"><h1>{esc(copy["h1"])}</h1><p class="intro">{esc(copy["intro"])}</p>{platform_actions(lang, tags)}</div>{product_media(lang, "hero")}</section>'
                     f'{proofs}<section class="final-acquisition"><h2>{esc(copy["final"])}</h2>{platform_actions(lang, tags)}</section>')
    elif group == "guide-subscription":
        body_kind = "subscription-page"
        offers = []
        for intent, pose in (("trial", "read"), ("pro", "pro")):
            params = {"lang": "tj" if lang == "tg" else lang, "intent": intent, **tags}
            offers.append(
                f'<section class="subscription-offer offer-{intent}">'
                f'<div class="offer-visual" data-panda-pose="{pose}" aria-hidden="true">'
                '<img src="/public-assets/logo.png" width="100" height="100" alt=""></div>'
                f'<div><h2>{esc(copy[intent + "_title"])}</h2><p>{esc(copy[intent + "_terms"])}</p>'
                f'<a class="install-link" href="{esc(with_attribution("/iphone-pwa", params))}">'
                f'{esc(copy[intent])}</a></div></section>'
            )
        main_html = (
            f'<div class="subscription-start"><header class="article-intro"><h1>{esc(page["h1"])}</h1></header>'
            f'{offers[0]}</div>{offers[1]}'
            f'<article class="site-article"><p class="intro">{esc(page["intro"])}</p>{sections}</article>'
        )
    else:
        marketing = group in {"hsk", "learn-chinese", "ai-teacher", "guide-features"}
        body_kind = "marketing-page" if marketing else "guide-page"
        related_html = ''.join(f'<a href="{esc(with_attribution(PAGE_PATHS[target][lang], tags))}">{esc(title)}</a>' for target, title, _ in related)
        contents = "".join(f'<a href="#section{i}">{esc(section[0])}</a>' for i, section in enumerate(page["sections"], 1))
        contents = f'<nav class="article-contents" aria-label="{esc(page["contents"])}">{contents}</nav>' if page.get("contents") else ""
        sources = "".join(f'<a href="{esc(url)}" rel="noopener">{esc(label)}</a>' for label, url in page.get("sources", ()))
        sources = f'<p class="article-sources">{SOURCE_LABELS[lang]}: {sources}</p>' if sources else ""
        main_html = (f'<header class="article-intro"><h1>{esc(page["h1"])}</h1><p class="intro">{esc(page["intro"])}</p></header>'
                     f'<article class="site-article">{contents}{sections}{sources}<div class="article-action">{download}</div><nav class="related-links">{related_html}</nav></article>')
    media_script = ""
    if body_kind == "subscription-page":
        # ALR-28: the shared character pack first, so the Pro Panda is the canonical one.
        media_script = ('<script src="/public-assets/character-pack.js?v=1" defer></script>'
                        '<script src="/public-assets/pro-panda.js?v=2" defer></script>')
    elif body_kind == "home-page":
        # The faint Panda behind the hero: the same drawing with moving joints.
        media_script = '<script src="/public-assets/panda-scenes.js?v=1" defer></script>'
    if body_kind in ("home-page", "subscription-page"):
        media_script += '<script src="/public-assets/media.js?v=6" defer></script>'
    footer_html = design_footer(lang, tags, path)
    schema = json.dumps(structured_data(path, origin), ensure_ascii=False).replace("<", "\\u003c")
    return f'''<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(page['title'])}</title><meta name="description" content="{esc(page['description'])}">
<meta name="application-name" content="HSK AI"><meta name="author" content="HSK AI">
<meta name="robots" content="index,follow">
<link rel="canonical" href="{esc(canonical)}">{hreflang}{verification}
<meta property="og:title" content="{esc(page['title'])}"><meta property="og:description" content="{esc(page['description'])}">
<meta property="og:type" content="website"><meta property="og:url" content="{esc(canonical)}">
<meta property="og:site_name" content="HSK AI"><meta property="og:image" content="{esc(origin)}/public-assets/social-cover.webp?v=2">
<meta property="og:image:alt" content="HSK AI"><meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(page['title'])}"><meta name="twitter:description" content="{esc(page['description'])}">
<meta name="twitter:image" content="{esc(origin)}/public-assets/social-cover.webp?v=2">
<link rel="alternate" type="text/plain" title="HSK AI AI information" href="/llms.txt"><link rel="icon" href="/public-assets/logo.png" type="image/png">
<link rel="stylesheet" href="/public-assets/site.css?v=14">
<link rel="stylesheet" href="/public-assets/navigation.css?v=4">
<script src="/public-assets/language.js?v=7" defer></script>
{media_script}
<script type="application/ld+json">{schema}</script></head>
<body class="public-page {body_kind}">{header_html}
<main id="main-content" tabindex="-1">{main_html}</main>{footer_html}</body></html>'''


def render_reference_page(path, settings_obj, tags=None):
    """Shared article layout for English reference and reviewed release news."""
    page = REFERENCE_PAGES[path]
    lang = page["lang"]
    localized = lang in SITE_DESIGN
    origin = public_origin(settings_obj)
    canonical = escape(origin + path)
    esc = escape
    labels = NEWS_LABELS[lang]
    robots = "noindex,follow" if page.get("noindex") else "index,follow"
    hreflang = "".join(
        f'<link rel="alternate" hreflang="{esc(code)}" href="{esc(origin + dest)}">'
        for code, dest in page.get("alternates", {}).items()
    )
    toc = "".join(
        f'<li><a href="#{esc(section_id)}">{esc(title)}</a></li>'
        for section_id, title, _ in page["sections"]
    )
    toc_html = f'<nav aria-label="Contents"><ul>{toc}</ul></nav>' if len(page["sections"]) > 1 else ""
    sections = "".join(
        f'<section id="{esc(section_id)}"><h2>{esc(title)}</h2><p>{esc(body)}</p></section>'
        for section_id, title, body in page["sections"]
    )
    if localized and page.get("published") and len(page["sections"]) == 1:
        sections = f'<p>{esc(page["sections"][0][2])}</p>'
    links = "".join(
        f'<li><a href="{esc(with_attribution(dest, tags or {}) if dest.startswith("/") else dest)}">{esc(title)}</a></li>'
        for dest, title in page["links"]
    )
    def date_html(value):
        return f'<time datetime="{esc(value)}">{esc(value)}</time>'

    def correction_html(items):
        if not items:
            return ""
        return f'<h3>{esc(labels[7])}</h3><ul>' + "".join(
            f'<li>{date_html(when)} — {esc(copy)}</li>' for when, copy in items
        ) + "</ul>"

    def release_details(item):
        return (
            f'<p>{esc(labels[3])}: {date_html(item["date"])} · '
            f'{esc(labels[4])}: {esc(item["version"])} · {esc(labels[5])}: {esc(item["platform"])}</p>'
            f'<p><a href="{esc(item["source_url"])}">{esc(labels[6])}</a></p>'
        )

    reviewed = ""
    if page.get("reviewed"):
        reviewed = f'<p>Reviewed: {date_html(page["reviewed"])}</p>'
    if page.get("published"):
        reviewed = release_details(dict(page, date=page["published"]))
    for item in page.get("entries", ()):
        title = esc(item["title"])
        if item["url"]:
            title = f'<a href="{esc(with_attribution(item["url"], tags or {}))}">{title}</a>'
        body = f'<p>{esc(item["body"])}</p>' if item["body"] else ""
        corrections = correction_html(item["corrections"]) if not item["url"] else ""
        sections += f'<section id="{esc(item["id"])}"><h2>{title}</h2><p>{esc(item["summary"])}</p>{release_details(item)}{body}{corrections}</section>'
    sections += correction_html(page.get("corrections", ()))
    source_heading = "Official sources and further reading" if path == "/knowledge/" else labels[6]
    header_html = design_header(path, lang, tags or {}) if localized else '<header class="site-header"><a class="brand" href="/"><img src="/public-assets/logo.png" width="42" height="42" alt="">HSK AI</a></header>'
    footer_html = design_footer(lang, tags or {}, path) if localized else '<footer class="site-footer"><a class="footer-brand" href="/">HSK AI</a><a href="/ru/">Русский</a><a href="/uz/">O‘zbekcha</a><a href="/tj/">Тоҷикӣ</a><a href="/knowledge/">Knowledge base (English)</a><a href="/release-notes/">Release notes (English)</a><a href="/terms">Terms of Use</a><a href="/privacy">Privacy Policy</a><a href="mailto:hskaiapp@gmail.com">Support</a></footer>'
    navigation_assets = ('<link rel="stylesheet" href="/public-assets/navigation.css?v=4">'
                         '<script src="/public-assets/language.js?v=7" defer></script>') if localized else ""
    body_kind = "guide-page" if localized else "legal-page"
    article_class = ' class="site-article"' if localized else ""
    related = (f'<nav><ul>{links}</ul></nav>' if localized
               else f'<section><h2>{esc(source_heading)}</h2><ul>{links}</ul></section>')
    schema = json.dumps(structured_data(path, origin), ensure_ascii=False).replace("<", "\\u003c")
    return f'''<!doctype html>
<html lang="{esc(lang)}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(page["title"])}</title><meta name="description" content="{esc(page["description"])}">
<meta name="robots" content="{robots}"><link rel="canonical" href="{canonical}">{hreflang}
<meta property="og:title" content="{esc(page["title"])}"><meta property="og:description" content="{esc(page["description"])}">
<meta property="og:type" content="website"><meta property="og:url" content="{canonical}"><meta property="og:site_name" content="HSK AI">
<link rel="alternate" type="text/plain" href="/llms.txt"><link rel="icon" href="/public-assets/logo.png" type="image/png"><link rel="stylesheet" href="/public-assets/site.css?v=14">
{navigation_assets}<script type="application/ld+json">{schema}</script></head>
<body class="public-page {body_kind}">{header_html}
<main id="main-content" tabindex="-1"><article{article_class}><h1>{esc(page["h1"])}</h1><p class="intro">{esc(page["intro"])}</p>{reviewed}{toc_html}{sections}{related}</article></main>
{footer_html}</body></html>'''


def render_google_signin_privacy(path, settings_obj):
    """Render the public Google Sign-In notice without landing-page analytics."""

    page = GOOGLE_SIGNIN_PRIVACY_PAGES[path]
    origin = public_origin(settings_obj)
    canonical = origin + (GOOGLE_SIGNIN_RU_CANONICAL if path == GOOGLE_SIGNIN_RU_ALIAS else path)
    esc = escape
    language_labels = (
        ("/privacy/google-sign-in/tj/", "Тоҷикӣ"),
        (GOOGLE_SIGNIN_RU_CANONICAL, "Русский"),
        ("/privacy/google-sign-in/uz/", "O‘zbekcha"),
    )
    language_links = "".join(
        f'<a href="{esc(dest)}">{label}</a>' for dest, label in language_labels
    )
    alternates = "".join(
        f'<link rel="alternate" hreflang="{esc(item["lang"])}" href="{esc(origin + dest)}">'
        for dest, item in GOOGLE_SIGNIN_PRIVACY_PAGES.items()
        if dest != GOOGLE_SIGNIN_RU_ALIAS
    ) + f'<link rel="alternate" hreflang="x-default" href="{esc(origin + GOOGLE_SIGNIN_RU_CANONICAL)}">'
    sections = "".join(
        f'<section><h2>{esc(title)}</h2><p>{esc(body)}</p></section>'
        for title, body in page["sections"]
    )
    footer_links = official_footer_links(page["lang"])
    return f'''<!doctype html>
<html lang="{esc(page["lang"])}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(page["title"])}</title><meta name="description" content="{esc(page["description"])}">
<meta name="robots" content="index,follow"><link rel="canonical" href="{esc(canonical)}">{alternates}
<meta property="og:title" content="{esc(page["title"])}"><meta property="og:description" content="{esc(page["description"])}">
<meta property="og:type" content="website"><meta property="og:url" content="{esc(canonical)}"><meta property="og:site_name" content="HSK AI">
<link rel="alternate" type="text/plain" title="HSK AI AI information" href="/llms.txt"><link rel="icon" href="/public-assets/logo.png" type="image/png"><link rel="stylesheet" href="/public-assets/site.css?v=14"></head>
<body class="public-page legal-page"><header class="site-header"><a class="brand" href="/"><img src="/public-assets/logo.png" width="40" height="40" alt="">HSK AI</a><nav class="language-switch" aria-label="Language">{language_links}</nav></header>
<main><article><p class="eyebrow">HSK AI · GOOGLE SIGN-IN</p><h1>{esc(page["h1"])}</h1><p class="intro">{esc(page["intro"])}</p>{sections}</article></main>
<footer class="site-footer"><span class="footer-brand">HSK AI · {esc(page["title"])} · {esc(page["updated"])}</span>{footer_links}</footer></body></html>'''
