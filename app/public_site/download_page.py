"""The download page in the reader's language, before any script runs.

`app/static/desktop-download.html` is written in Russian and its script
translates it in the browser. A search engine files a page under the title and
the words it is served with, so the Uzbek and Tajik pages leave the server
already translated, each at its own address.
"""

from html import escape
import re

from starlette.datastructures import QueryParams

from app.bot.generated.course_i18n import COURSE_MESSAGES
from app.public_site.app_downloads_render import (
    download_pwa_href,
    downloads_section,
    structured_data,
)
from app.public_site.content import (
    DOWNLOAD_PAGE_WORDS,
    DOWNLOAD_PAGES,
    HOME_PATHS,
    NAV_LABELS,
    PAGE_PATHS,
)
from app.public_site.render import LANGUAGE_CODES, LANGUAGE_NAMES, download_link


APP_DOWNLOADS_MARKER = "<!--APP-DOWNLOADS-->"


def download_language(path, query_params=None):
    """The address decides; /download and its aliases may still carry ?lang=."""
    for language, page in DOWNLOAD_PAGES.items():
        if path == page["path"] and language != "ru":
            return language
    asked = query_params.getlist("lang") if query_params is not None else []
    return next((language for language, code in LANGUAGE_CODES.items() if asked == [code]), "ru")


def _translated(html, language):
    code = LANGUAGE_CODES[language]
    page = DOWNLOAD_PAGES[language]
    labels = NAV_LABELS[language]
    words = COURSE_MESSAGES[code]
    copy = {key.removeprefix("downloadPage."): value for key, value in words.items()
            if key.startswith("downloadPage.")}

    def put(pattern, value):
        nonlocal html
        html, found = re.subn(pattern, lambda match: match[1] + escape(value(match) if callable(value) else value), html)
        if not found:
            raise ValueError(f"The download page has no place for {pattern}")

    put(r'(<html lang=")[^"]*', language)
    put(r"(<title>)[^<]*", page["title"])
    for name in ("og:title", "twitter:title"):
        put(rf'(<meta (?:name|property)="{name}" content=")[^"]*', page["title"])
    for name in ("description", "og:description", "twitter:description"):
        put(rf'(<meta\s+(?:name|property)="{name}"\s+content=")[^"]*', page["description"])
    put(r'(<h1 id="page-title">)[^<]*', page["h1"])

    # The header: the same words and addresses as on the other pages.
    links = {"home": HOME_PATHS[language], "courses": PAGE_PATHS["hsk"][language],
             "features": PAGE_PATHS["guide-features"][language], "guide": PAGE_PATHS["guide"][language],
             "download": download_link(language), "start": f"/iphone-pwa?login=1&lang={code}"}
    put(r'(<a\b[^>]*data-site-nav="(\w+)"[^>]*href=")[^"]*', lambda match: links[match[2]])
    put(r'(data-nav-i18n="(\w+)"[^>]*>)[^<]*', lambda match: labels[match[2]])
    put(r'(<a class="start-link"[^>]*>)[^<]*', labels["start"])
    put(r"(<span data-site-selected-lang>)[^<]*", LANGUAGE_NAMES[language])
    current = ' aria-current="page"'
    html = html.replace(f'<a data-language="ru" lang="ru" href="/download?lang=ru"{current}>',
                        '<a data-language="ru" lang="ru" href="/download?lang=ru">')
    html = html.replace(f'<a data-language="{code}"', f'<a data-language="{code}"{current}')

    # Everything the script would translate, from the catalogue it reads.
    put(r'(data-i18n="(\w+)"[^>]*>)[^<]*', lambda match: copy[match[2]])
    for key, (title, body) in zip(("one", "two", "three"), page["steps"]):
        put(rf'(data-step-title="{key}">)[^<]*', title)
        put(rf'(data-step-body="{key}">)[^<]*', body)
    put(r'(id="security-title"[^>]*>)[^<]*', copy["androidSecurityTitle"])
    put(r"(<p data-security-copy>)[^<]*", copy["androidSecurity"])
    put(r"(<h2 id=\"ios-video-title\"[^>]*>)[^<]*", copy["iosSecurityTitle"])
    put(r"(data-referral-code-label>)[^<]*", copy["referralCodeLabel"])
    put(r"(data-referral-copy>)[^<]*", copy["referralCopy"])
    put(r'(data-transfer-link aria-label=")[^"]*', copy["manualLinkLabel"])
    put(r'(data-quick-guide-close-aria\s+aria-label=")[^"]*', copy["quickGuideCloseAria"])
    put(r'(role="progressbar"\s+aria-label=")[^"]*', copy["quickGuideProgress"])
    for russian, word in DOWNLOAD_PAGE_WORDS.items():
        html = html.replace(f'"{russian}"', f'"{escape(word[language])}"')
        html = html.replace(f">{russian}<", f">{escape(word[language])}<")
    return html


def render_download_page(html, status, *, path, origin, query_params=None):
    """Fill the page file for one address, in that address's language."""
    language = download_language(path, query_params)
    code = LANGUAGE_CODES[language]
    page_path = DOWNLOAD_PAGES[language]["path"]
    html = html.replace('<link rel="canonical" href="/download">',
                        f'<link rel="canonical" href="{page_path}">')
    html = html.replace('<meta property="og:url" content="/download">',
                        f'<meta property="og:url" content="{page_path}">')
    # Search engines and social cards need whole addresses.
    html = re.sub(r'(<link rel="(?:canonical|alternate)"(?: hreflang="[\w-]+")? href=")(?=/)', rf"\1{origin}", html)
    html = re.sub(r'(<meta (?:name|property)="(?:og:url|og:image|twitter:image)" content=")(?=/)', rf"\1{origin}", html)
    if language != "ru":
        html = _translated(html, language)
        kept = query_params.multi_items() if query_params is not None else []
        query_params = QueryParams([item for item in kept if item[0] != "lang"] + [("lang", code)])
    # The static footer and the script-free list share one safe PWA handoff.
    pwa = escape(download_pwa_href(query_params), quote=True)
    html = html.replace('href="/iphone-pwa"', f'href="{pwa}"')
    section = downloads_section(status, origin=origin, language=code, query_params=query_params)
    html = html.replace(APP_DOWNLOADS_MARKER, section, 1)
    schema = structured_data(status, origin=origin, page_url=page_path)
    return html.replace("</head>", schema + "</head>", 1)
