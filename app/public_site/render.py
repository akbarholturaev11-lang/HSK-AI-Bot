"""HTML rendering with escaped copy and a single canonical URL inventory."""
import json
import re
from html import escape
from urllib.parse import urlencode, urlsplit

from app.public_site.content import (
    CTA,
    DOWNLOAD_CTA,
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
# The default legal notice and legacy explicit Russian URL have identical copy.
GOOGLE_SIGNIN_RU_CANONICAL = "/privacy/google-sign-in/"
GOOGLE_SIGNIN_RU_ALIAS = "/privacy/google-sign-in/ru/"
# Search-friendly real variants of the same brand, in preference order.
# The site's primary name remains HSK AI, with a single canonical root.
BRAND_ALTERNATE_NAMES = ("HSKAI", "HSK-AI", "HSK Ai", "HSK AI App", "hskai.app")


def translated_path(path, lang):
    page = PAGES[path]
    group = page.get("translation_group")
    alternates = PAGE_TRANSLATIONS.get(group, {})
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


def official_footer_links(lang):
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
    help_html = "".join(
        f'<a href="{escape(url, quote=True)}" rel="noopener noreferrer">{escape(label)}</a>'
        for label, url in help_links
    )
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
        {"@type": "WebPage", "@id": origin + path + "#page", "url": origin + path,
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


def render_page(path, settings_obj, tags=None):
    tags = tags or {}
    page = PAGES[path]
    lang = page["lang"]
    origin = public_origin(settings_obj)
    canonical = origin + path
    esc = escape
    group = page.get("translation_group")
    alternates = PAGE_TRANSLATIONS.get(group, {lang: path})
    hreflang = "".join(f'<link rel="alternate" hreflang="{code}" href="{esc(origin + dest)}">'
                       for code, dest in alternates.items())
    verification = ""
    for field, name in (("GOOGLE_SITE_VERIFICATION", "google-site-verification"),
                        ("BING_SITE_VERIFICATION", "msvalidate.01")):
        token = getattr(settings_obj, field, "").strip()
        if token:
            verification += f'<meta name="{name}" content="{esc(token)}">'
    labels = NAV_LABELS[lang]
    nav_paths = (
        ("courses", PAGE_PATHS["hsk"].get(lang, "/tj/hsk/")),
        ("features", PAGE_PATHS["guide-features"].get(lang, "/tj/guide/features/")),
        ("guide", PAGE_PATHS["guide"].get(lang, "/tj/guide/")),
        ("download", with_attribution(DOWNLOAD_PATH, {"lang": "tj" if lang == "tg" else lang})),
    )
    active_nav = (
        "courses" if page.get("translation_group") == "hsk"
        else "features" if page.get("translation_group") == "guide-features"
        else "guide" if str(page.get("translation_group", "")).startswith("guide")
        else None
    )
    aria_current = ' aria-current="page"'
    nav_items = "".join(
        f'<a data-site-nav="{key}" href="{esc(with_attribution(dest, tags) if key != "download" else with_attribution(DOWNLOAD_PATH, {"lang": "tj" if lang == "tg" else lang, **tags}))}"'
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
    hsk_sample = render_hsk_public_sample(lang) if group == "hsk" else ""
    sections = "".join(
        f'<section class="content-card" id="{"hsk" + str(i + 1) if group == "hsk" and i < 4 else "section" + str(i + 1)}">'
        f'<h2>{esc(title)}</h2><p>{esc(body)}</p>{hsk_sample if i == 0 else ""}</section>'
        for i, (title, body) in enumerate(page["sections"]))
    related = RELATED_LINKS.get(page.get("content_group"), {}).get(lang, ())
    cards = "".join(
        f'<a class="topic-card" href="{esc(with_attribution(PAGE_PATHS[target][lang], tags))}">'
        f'<span>{esc(title)}</span><p>{esc(description)}</p><span class="card-arrow" aria-hidden="true">↗</span></a>'
        for target, title, description in related
    )
    cta_url = "/go/telegram?" + urlencode({"page": path, **tags})
    cta = f'<a class="cta" href="{esc(cta_url)}" rel="nofollow">{esc(CTA[lang])} <span aria-hidden="true">↗</span></a>'
    course_url = with_attribution(PAGE_PATHS["hsk"][lang], tags)
    primary_label = {"tg": "Курсҳои HSK 1–4", "ru": "Изучить курсы HSK", "uz": "HSK kurslarini ko‘rish"}[lang]
    primary = f'<a class="course-cta" href="{esc(course_url)}">{esc(primary_label)} <span aria-hidden="true">↗</span></a>'
    download_url = with_attribution(DOWNLOAD_PATH, {"lang": "tj" if lang == "tg" else lang, **tags})
    secondary = f'<a data-site-nav="download" class="secondary-cta" href="{esc(download_url)}">{esc(DOWNLOAD_CTA[lang])}</a>'
    language_menu_label = {"tg": "Интихоби забон", "ru": "Выбрать язык", "uz": "Tilni tanlash"}[lang]
    product_titles = {"tg": "HSK AI дар як нигоҳ", "ru": "Что входит в HSK AI", "uz": "HSK AI nimalarni o‘z ichiga oladi"}[lang]
    product_rows = {
        "tg": [("HSK 1–4", "Дарсҳо, луғат ва машқҳо"), ("AI", "Шарҳи калима ва саволу ҷавоб"), ("Android · macOS · Windows", "Барномаҳо ва саҳифаи боргирӣ"), ("Telegram Mini App", "Яке аз роҳҳои истифода")],
        "ru": [("HSK 1–4", "Уроки, словарь и практика"), ("AI", "Разбор слов и ответы на вопросы"), ("Android · macOS · Windows", "Приложения и загрузки"), ("Telegram Mini App", "Дополнительный способ доступа")],
        "uz": [("HSK 1–4", "Darslar, lug‘at va mashqlar"), ("AI", "So‘z izohi va savol-javob"), ("Android · macOS · Windows", "Ilovalar va yuklab olish"), ("Telegram Mini App", "Foydalanish usullaridan biri")],
    }[lang]
    product_rows_html = "".join(f'<div><dt>{esc(term)}</dt><dd>{esc(detail)}</dd></div>' for term, detail in product_rows)
    product_summary = f'<aside class="product-summary" aria-label="{esc(product_titles)}"><p class="eyebrow">HSK AI · PLATFORM</p><h2>{esc(product_titles)}</h2><dl>{product_rows_html}</dl></aside>'
    hero_kicker = {
        "tg": {"guide": "РОҲНАМОИ HSK AI", "default": "HSK 1–4 · ANDROID · DESKTOP · MINI APP"},
        "ru": {"guide": "РУКОВОДСТВО HSK AI", "default": "HSK 1–4 · ANDROID · DESKTOP · MINI APP"},
        "uz": {"guide": "HSK AI QO‘LLANMASI", "default": "HSK 1–4 · ANDROID · DESKTOP · MINI APP"},
    }[lang]["guide" if str(page.get("translation_group", "")).startswith("guide") else "default"]
    section_heading = {
        "tg": "Аз куҷо идома диҳед",
        "ru": "Выберите следующий шаг",
        "uz": "Keyingi qadamni tanlang",
    }[lang]
    privacy = {
        "tg": "Мо кушодани саҳифа ва гузариш ба ботро бо нишонаҳои маърака дар сабти сервер ва омори ҷамъбастии ҳаррӯза ҳисоб мекунем. Ин саҳифа кукиҳои таҳлилӣ намегузорад ва ташрифро ба ҳисоби Telegram пайваст намекунад.",
        "ru": "Мы учитываем открытие страницы и переход к боту с метками кампании в серверном журнале и анонимной дневной статистике. Страница не устанавливает аналитические cookie и не связывает посещение с аккаунтом Telegram.",
        "uz": "Sahifa ochilishi va botga o‘tishni kampaniya belgilari bilan server jurnalida va anonim kunlik jamlanma statistikada hisoblaymiz. Sahifa analytics cookie o‘rnatmaydi va tashrifni Telegram hisobiga bog‘lamaydi.",
    }[lang]
    # A real, small HTML link, readable without JS; never shown inside Google Play.
    pwa_subscription_link = ""
    if page.get("translation_group") == "guide-subscription":
        pwa_label = {
            "tg": "Обуна дар браузер (PWA)",
            "ru": "Оформить Pro в браузере (PWA)",
            "uz": "Brauzerda Pro olish (PWA)",
        }[lang]
        pwa_subscription_link = f' <a class="pwa-subscription-link" href="/iphone-pwa">{esc(pwa_label)}</a>'
    footer_links = official_footer_links(lang)
    schema = json.dumps(structured_data(path, origin), ensure_ascii=False).replace("<", "\\u003c")
    body_kind = "guide-page" if str(page.get("translation_group", "")).startswith("guide") else "marketing-page"
    related_section = (
        f'<aside class="related"><h2>{esc(section_heading)}</h2><div class="topic-grid">{cards}</div></aside>'
        if cards else ""
    )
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
<link rel="stylesheet" href="/public-assets/site.css?v=5">
<link rel="stylesheet" href="/public-assets/navigation.css?v=2">
<script src="/public-assets/language.js?v=4" defer></script>
<script type="application/ld+json">{schema}</script></head>
<body class="public-page {body_kind}"><header class="site-header"><a data-site-nav="home" class="brand" href="{esc(with_attribution(HOME_PATHS[lang], tags))}"><img src="/public-assets/logo.png" width="42" height="42" alt="">HSK AI</a>
<nav class="main-nav" aria-label="{nav_aria}">{nav_items}</nav><details class="language-switch"><summary aria-label="{esc(language_menu_label)}" title="{esc(language_menu_label)}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c-5 5-5 13 0 18M12 3c5 5 5 13 0 18"/></svg><span>{esc(LANGUAGE_NAMES[lang])}</span></summary><div class="language-menu">{nav}</div></details>{mobile_nav}</header>
<main><section class="hero"><div class="hero-copy"><p class="eyebrow">{esc(hero_kicker)}</p><h1>{esc(page['h1'])}</h1><p class="intro">{esc(page['intro'])}{pwa_subscription_link}</p><div class="actions">{primary}{secondary}</div></div>
{product_summary}</section>
<article class="content-grid">{sections}</article>{related_section}
<div class="closing"><p>{esc({"tg": "Дар Telegram Mini App низ дастрас аст.", "ru": "Также доступно в Telegram Mini App.", "uz": "Telegram Mini App orqali ham foydalanish mumkin."}[lang])}</p>{cta}</div></main><footer class="site-footer"><a class="footer-brand" href="/">HSK AI</a> · Тоҷикӣ / Русский / O‘zbekcha{footer_links}<details><summary>{esc(labels['language'])}: {esc(LANGUAGE_NAMES[lang])}</summary><p>{privacy}</p></details></footer></body></html>'''


def render_reference_page(path, settings_obj, tags=None):
    """Shared article layout for English reference and reviewed release news."""
    page = REFERENCE_PAGES[path]
    lang = page["lang"]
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
    toc_html = f'<nav aria-label="Contents"><ul>{toc}</ul></nav>' if toc else ""
    sections = "".join(
        f'<section id="{esc(section_id)}"><h2>{esc(title)}</h2><p>{esc(body)}</p></section>'
        for section_id, title, body in page["sections"]
    )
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
    schema = json.dumps(structured_data(path, origin), ensure_ascii=False).replace("<", "\\u003c")
    return f'''<!doctype html>
<html lang="{esc(lang)}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(page["title"])}</title><meta name="description" content="{esc(page["description"])}">
<meta name="robots" content="{robots}"><link rel="canonical" href="{canonical}">{hreflang}
<meta property="og:title" content="{esc(page["title"])}"><meta property="og:description" content="{esc(page["description"])}">
<meta property="og:type" content="website"><meta property="og:url" content="{canonical}"><meta property="og:site_name" content="HSK AI">
<link rel="alternate" type="text/plain" href="/llms.txt"><link rel="icon" href="/public-assets/logo.png" type="image/png"><link rel="stylesheet" href="/public-assets/site.css?v=5">
<script type="application/ld+json">{schema}</script></head>
<body class="public-page legal-page"><header class="site-header"><a class="brand" href="/"><img src="/public-assets/logo.png" width="42" height="42" alt="">HSK AI</a></header>
<main><article><h1>{esc(page["h1"])}</h1><p class="intro">{esc(page["intro"])}</p>{reviewed}{toc_html}{sections}<section><h2>{esc(source_heading)}</h2><ul>{links}</ul></section></article></main>
<footer class="site-footer"><a class="footer-brand" href="/">HSK AI</a><a href="/ru/">Русский</a><a href="/uz/">O‘zbekcha</a><a href="/tj/">Тоҷикӣ</a><a href="/knowledge/">Knowledge base (English)</a><a href="/release-notes/">Release notes (English)</a><a href="/terms">Terms of Use</a><a href="/privacy">Privacy Policy</a><a href="mailto:hskaiapp@gmail.com">Support</a></footer></body></html>'''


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
<link rel="alternate" type="text/plain" title="HSK AI AI information" href="/llms.txt"><link rel="icon" href="/public-assets/logo.png" type="image/png"><link rel="stylesheet" href="/public-assets/site.css?v=5"></head>
<body class="public-page legal-page"><header class="site-header"><a class="brand" href="/"><img src="/public-assets/logo.png" width="40" height="40" alt="">HSK AI</a><nav class="language-switch" aria-label="Language">{language_links}</nav></header>
<main><article><p class="eyebrow">HSK AI · GOOGLE SIGN-IN</p><h1>{esc(page["h1"])}</h1><p class="intro">{esc(page["intro"])}</p>{sections}</article></main>
<footer class="site-footer"><span class="footer-brand">HSK AI · {esc(page["title"])} · {esc(page["updated"])}</span>{footer_links}</footer></body></html>'''
