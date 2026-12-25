import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.public_site import (
    GOOGLE_VERIFICATION_FILENAME,
    SITEMAP_PATHS,
    create_public_site_router,
    indexnow_payload,
)
from app.public_site.content import DOWNLOAD_PATH, GOOGLE_SIGNIN_PRIVACY_PAGES, HOME_PATHS, NEWS_PATHS, PAGE_TRANSLATIONS, PAGES, REFERENCE_PAGES
from app.public_site.render import (
    GOOGLE_SIGNIN_RU_ALIAS, GOOGLE_SIGNIN_RU_CANONICAL, HOME_RU_ALIAS, HOME_RU_CANONICAL,
    attribution, canonical_path, public_origin,
)

ORIGIN = "https://learn.example.com"


def settings(**kwargs):
    return SimpleNamespace(**{"PUBLIC_SITE_URL": ORIGIN, "INDEXNOW_KEY": "", **kwargs})


class Tags(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def find(self, tag, **attrs):
        return [a for t, a in self.tags if t == tag and all(a.get(k) == v for k, v in attrs.items())]


# Robots RFC uses longest matching rule; urllib.robotparser doesn't support $/*.
def allowed(text, agent, path):
    groups = text.split("\n\n")
    group = next(g for g in groups if g.startswith(f"User-agent: {agent}\n"))
    matches = []
    for line in group.splitlines()[1:]:
        action, value = line.split(": ", 1)
        pattern = re.escape(value).replace(r"\*", ".*").replace(r"\$", "$")
        if re.match(pattern, path):
            matches.append((len(value.replace("*", "").replace("$", "")), action == "Allow"))
    return max(matches, default=(0, True))[1]


class PublicSiteTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.app = FastAPI()
        self.app.include_router(create_public_site_router(settings_obj=settings()))
        self.client = AsyncClient(transport=ASGITransport(app=self.app), base_url=ORIGIN)

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_railway_host_moves_only_public_html_to_official_domain(self):
        from app.api.public_site import (
            LEGACY_RAILWAY_PUBLIC_HOST, legacy_public_site_redirect,
        )
        from fastapi import Request
        from starlette.requests import Request as StarletteRequest

        assert Request is StarletteRequest
        official = "https://hskai.app"
        old = "https://" + LEGACY_RAILWAY_PUBLIC_HOST
        app = FastAPI()
        app.include_router(create_public_site_router(
            settings_obj=settings(PUBLIC_SITE_URL=official)
        ))
        @app.get("/api/private-probe")
        async def private_probe():
            return {"safe": True}

        async with AsyncClient(transport=ASGITransport(app=app),
                               base_url=official, follow_redirects=False) as client:
            # Every existing language/guide page, public privacy and legal page
            # gets an exact-path 301; no unexpected home-page catch-all.
            from app.public_site.content import REFERENCE_PAGES
            paths = tuple(PAGES) + tuple(REFERENCE_PAGES) + tuple(GOOGLE_SIGNIN_PRIVACY_PAGES) + (
                "/privacy", "/terms", "/account-deletion",
            )
            for path in paths:
                moved = await client.get(old + path)
                self.assertEqual(moved.status_code, 301, path)
                self.assertEqual(moved.headers["location"], official + path)
                self.assertEqual(moved.headers["cache-control"], "public, max-age=300")
                original = await client.get(official + path)
                self.assertEqual(original.status_code, 200, path)
                moved_head = await client.head(old + path)
                self.assertEqual(moved_head.status_code, 301, path)
                self.assertEqual(moved_head.headers["location"], official + path)
                original_head = await client.head(official + path)
                self.assertEqual(original_head.status_code, 200, path)
                self.assertEqual(original_head.content, b"")

            # Critical service endpoints, ownership checks and crawler discovery
            # must stay on the old host; never redirect the whole Railway domain.
            for path in (
                "/robots.txt", "/sitemap.xml", "/llms.txt",
                "/google4575dc78c69e5824.html", "/public-assets/logo.png",
            ):
                response = await client.get(old + path)
                self.assertEqual(response.status_code, 200, path)
                self.assertNotIn("location", response.headers)
            self.assertEqual((await client.get(old + "/api/private-probe")).json(),
                             {"safe": True})
            self.assertEqual((await client.get(old + "/unknown-private-path")).status_code, 404)
            self.assertEqual((await client.get(official + "/ru/")).status_code, 200)
            # Referral campaign tag remains, arbitrary auth token does not.
            forwarded = await client.get(old + "/ru/?utm_source=organic&token=secret")
            self.assertEqual(forwarded.headers["location"],
                             official + "/ru/?utm_source=organic")

        # The download route is owned by main.py, so test the shared pure guard
        # without initializing Telegram polling, OAuth or the database.
        def request_for(path, query=b""):
            return StarletteRequest({
                "type": "http", "method": "GET", "scheme": "https",
                "path": path, "raw_path": path.encode(), "query_string": query,
                "headers": [(b"host", LEGACY_RAILWAY_PUBLIC_HOST.encode())],
                "server": (LEGACY_RAILWAY_PUBLIC_HOST, 443),
                "client": ("127.0.0.1", 9000),
            })
        for path in ("/download", "/apps", "/desktop-download",
                     "/desktop-download.html"):
            redirect = legacy_public_site_redirect(
                request_for(path, b"lang=uz&utm_campaign=seo&token=private"),
                official,
            )
            self.assertEqual(redirect.status_code, 301)
            self.assertEqual(
                redirect.headers["location"],
                official + path + "?utm_campaign=seo&lang=uz",
            )
        for path in ("/api/v3/apps/public-status", "/iphone-pwa",
                     "/api/account-deletion/status", "/webhook"):
            self.assertIsNone(legacy_public_site_redirect(request_for(path), official))
        self.assertIsNone(legacy_public_site_redirect(
            request_for("/"), "https://unrelated.example"
        ))
        self.assertIn(
            "legacy_public_site_redirect(request, public_origin(settings))",
            Path("app/main.py").read_text(encoding="utf-8"),
        )

    async def test_guide_canonicals_use_official_domain_with_legacy_fallback(self):
        # The Railway URL remains the bot/API origin, not the indexed site.
        old = "https://telegram-chinese-bot-production.up.railway.app/course-v3.html"
        app = FastAPI()
        app.include_router(create_public_site_router(
            settings_obj=settings(PUBLIC_SITE_URL="", MINI_APP_BASE_URL=old)
        ))
        async with AsyncClient(transport=ASGITransport(app=app),
                               base_url="https://hskai.app") as client:
            for path in ("/tj/guide/", "/uz/guide/"):
                response = await client.get(path)
                self.assertEqual(response.status_code, 200)
                canonical = Tags(response.text).find("link", rel="canonical")
                self.assertEqual(len(canonical), 1)
                self.assertEqual(canonical[0]["href"], "https://hskai.app" + path)
                self.assertNotIn('rel="canonical" href="https://telegram-', response.text)
            sitemap = await client.get("/sitemap.xml")
            self.assertIn("<loc>https://hskai.app/tj/guide/</loc>", sitemap.text)
            self.assertIn("<loc>https://hskai.app/uz/guide/</loc>", sitemap.text)
            # Previously indexed Railway copies must 301 to the official URL.
            for path in ("/tj/guide/", "/uz/guide/"):
                redirect = await client.get(
                    "https://telegram-chinese-bot-production.up.railway.app" + path,
                    follow_redirects=False,
                )
                self.assertEqual(redirect.status_code, 301)
                self.assertEqual(redirect.headers["location"], "https://hskai.app" + path)

    async def test_legal_canonicals_use_configured_origin(self):
        for path in ("/privacy", "/terms", "/account-deletion"):
            with self.subTest(path=path):
                response = await self.client.get(
                    path + "?utm_source=test", headers={"host": "untrusted.example"}
                )
                self.assertEqual(response.status_code, 200)
                links = Tags(response.text).find("link", rel="canonical")
                self.assertEqual(links, [{"rel": "canonical", "href": ORIGIN + path}])

    async def test_privacy_describes_friends_only_while_everyone_has_them(self):
        testers = {"COURSE_FRIENDS_ENABLED": False, "COURSE_FRIENDS_ALLOWLIST": "1,2"}
        for config, shown in ((testers, False), ({"COURSE_FRIENDS_ENABLED": True}, True)):
            app = FastAPI()
            app.include_router(create_public_site_router(settings_obj=settings(**config)))
            async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
                page = (await client.get("/privacy")).text
            self.assertEqual("Friends and younger learners" in page, shown)
            self.assertNotIn("__FRIENDS", page)
            self.assertIn(f"Effective date: {'23 December 2026' if shown else '3 November 2026'}<", page)

    async def test_account_deletion_request_is_accessible_outside_app(self):
        page = await self.client.get("/account-deletion")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Request deletion of your HSK AI account", page.text)
        self.assertIn("https://t.me/darsi_chini_bot?start=account_deletion", page.text)
        self.assertIn("Request deletion", page.text)
        self.assertIn('data-provider="google"', page.text)
        self.assertIn('data-provider="apple"', page.text)
        self.assertIn('data-provider="telegram"', page.text)
        self.assertIn("JavaScript is needed for Google or Apple verification", page.text)
        self.assertIn("within 30 days", page.text)
        self.assertIn("Approved payment records", page.text)
        self.assertIn("Pending and rejected payment records", page.text)
        self.assertIn("partner payout evidence, payout details and ledger notes", page.text)
        self.assertIn("Completion status is retained for 30 days after processing", page.text)
        self.assertIn("Check request status", page.text)
        self.assertIn("does not cancel automatic renewal", page.text)
        self.assertEqual(page.headers["cache-control"], "no-store")
        self.assertEqual(page.headers["referrer-policy"], "no-referrer")
        self.assertIn("frame-ancestors 'none'", page.headers["content-security-policy"])
        self.assertNotIn("telegram-web-app.js", page.text)
        self.assertIn("/account-deletion", (await self.client.get("/privacy")).text)
        self.assertIn("/account-deletion", SITEMAP_PATHS)

    async def test_account_deletion_script_is_public_without_auth_or_database(self):
        script = await self.client.get("/public-assets/account-deletion.js")
        self.assertEqual(script.status_code, 200)
        self.assertIn("javascript", script.headers["content-type"])
        self.assertIn("/api/account-deletion/", script.text)
        self.assertNotIn("localStorage", script.text)
        self.assertNotIn("sessionStorage", script.text)
        self.assertNotIn("Authorization", script.text)
        self.assertNotIn("Bearer", script.text)
        self.assertEqual((await self.client.get("/public-assets/not-public.js")).status_code, 404)

    async def test_all_html_metadata_source_and_schemas(self):
        titles, descriptions = set(), set()
        for path, page in PAGES.items():
            response = await self.client.get(path + "?utm_source=test", headers={"host": "untrusted.example"})
            self.assertEqual(response.status_code, 200, path)
            html = response.text
            parsed = Tags(html)
            self.assertEqual(len(parsed.find("h1")), 1)
            self.assertIn(page["h1"], html)
            # The explicit Russian home repeats the root, so it names the root as the page.
            canonical = HOME_RU_CANONICAL if path == HOME_RU_ALIAS else path
            self.assertEqual(parsed.find("link", rel="canonical")[0]["href"], ORIGIN + canonical)
            self.assertEqual(parsed.find("meta", property="og:url")[0]["content"], ORIGIN + canonical)
            self.assertEqual(parsed.find("meta", name="description")[0]["content"], page["description"])
            self.assertEqual(parsed.find("meta", name="robots")[0]["content"], "index,follow")
            self.assertIn("HSK AI", html)
            self.assertIn("darsi_chini_bot", html)
            if page.get("translation_group") == "hsk":
                self.assertIn("HSK 1", html)
            self.assertNotIn("telegram-web-app.js", html)
            self.assertEqual(parsed.find("html")[0]["lang"], page["lang"])
            for prop in ("og:title", "og:description", "og:type", "og:url", "og:image"):
                self.assertTrue(parsed.find("meta", property=prop))
            self.assertEqual(parsed.find("meta", name="twitter:card")[0]["content"], "summary_large_image")
            expected = PAGE_TRANSLATIONS.get(
                page.get("translation_group"),
                {page["lang"]: path},
            )
            self.assertEqual(
                {t["hreflang"]: t["href"] for t in parsed.find("link", rel="alternate") if "hreflang" in t},
                {lang: ORIGIN + (HOME_RU_CANONICAL if p == HOME_RU_ALIAS else p)
                 for lang, p in expected.items()},
            )
            graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)[1])["@graph"]
            self.assertTrue({"Organization", "WebSite", "SoftwareApplication", "WebPage"}.issubset({n["@type"] for n in graph}))
            webpage = next(n for n in graph if n["@type"] == "WebPage")
            self.assertEqual(webpage["url"], ORIGIN + canonical)
            website = next(n for n in graph if n["@type"] == "WebSite")
            self.assertEqual(website["name"], "HSK AI")
            self.assertEqual(website["url"], ORIGIN + "/")
            self.assertEqual(
                website["alternateName"],
                ["HSKAI", "HSK-AI", "HSK Ai", "HSK AI App", "hskai.app"],
            )
            org = next(n for n in graph if n["@type"] == "Organization")
            self.assertEqual(org["alternateName"], website["alternateName"])
            application = next(n for n in graph if n["@type"] == "SoftwareApplication")
            self.assertEqual(application["url"], ORIGIN + "/")
            self.assertEqual(
                application["alternateName"],
                ["HSKAI", "HSK-AI", "HSK Ai", "HSK AI App"],
            )
            self.assertTrue(parsed.find("a", **{"class": "footer-brand", "href": "/"}))
            self.assertFalse(any("aggregateRating" in n or "review" in n for n in graph))
            if path == "/tj/hsk/":
                self.assertEqual([n["name"] for n in graph if n["@type"] == "Course"], [f"HSK {i}" for i in range(1, 5)])
                for i in range(1, 5):
                    self.assertTrue(parsed.find("section", id=f"hsk{i}"))
            if path == "/":
                self.assertEqual(len(parsed.find("a", **{"class": "install-link"})), 4)
                self.assertIn(DOWNLOAD_PATH, html)
            titles.add(page["title"])
            descriptions.add(page["description"])
        self.assertEqual(len(titles), len(PAGES))
        self.assertEqual(len(descriptions), len(PAGES))

    async def test_localized_course_sample_uses_only_existing_public_projection(self):
        from app.services.course_sales_preview import public_sales_preview
        preview = public_sales_preview()
        self.assertIsNotNone(preview)
        for lang, locale in (("ru", "ru"), ("uz", "uz"), ("tj", "tj")):
            response = await self.client.get(f"/{lang}/hsk/")
            self.assertEqual(response.status_code, 200)
            html = response.text
            self.assertIn("HSK 2.0", html)
            self.assertIn("HSK 3.0", html)
            self.assertIn("N1–N3", html)
            first = html.split('<section class="content-card" id="hsk1">', 1)[1].split("</section>", 1)[0]
            self.assertEqual(len(Tags(first).find("span", lang="zh-Hans")), 3)
            for item in preview["outcome"]["can_do"]:
                from html import escape
                self.assertIn(escape(item["zh"]), first)
                self.assertIn(escape(item["pinyin"]), first)
                self.assertIn(escape(item["translation"][locale]), first)
            self.assertNotIn("next_outcome_preview", html)
            self.assertNotIn("active_words", html)
        self.assertNotIn('lang="zh-Hans"', (await self.client.get("/ru/")).text)

    async def test_course_sample_failure_does_not_break_public_html(self):
        from unittest.mock import patch
        with patch("app.public_site.render.public_sales_preview", return_value=None):
            response = await self.client.get("/uz/hsk/")
            self.assertEqual(response.status_code, 200)
            self.assertNotIn('lang="zh-Hans"', response.text)
            self.assertIn("HSK 1", response.text)

    async def test_beginner_and_ai_pages_have_worked_examples(self):
        for lang in ("ru", "uz", "tj"):
            beginner = (await self.client.get(f"/{lang}/learn-chinese/")).text
            for value in ("妈", "mā", "马", "mǎ", "你学中文吗？", "Nǐ xué Zhōngwén ma?"):
                self.assertIn(value, beginner)
            ai = (await self.client.get(f"/{lang}/ai-chinese-teacher/")).text
            for value in ("我学中文。", "Wǒ xué Zhōngwén."):
                self.assertIn(value, ai)

    async def test_existing_topic_examples_and_iphone_access_are_consistent(self):
        for lang, device, tone, question, order in (
            ("ru", "PWA для iPhone", "Первый тон ровный", "в конце утвердительного предложения", "сначала идёт подлежащее"),
            ("uz", "iPhone uchun PWA", "Birinchi ohang tekis", "darak gap oxirida", "avval ega, keyin fe’l"),
            ("tj", "PWA барои iPhone", "Оҳанги якум баланду ҳамвор", "дар охири ҷумлаи хабарӣ", "аввал мубтадо, баъд феъл"),
        ):
            hsk = await self.client.get(f"/{lang}/hsk/")
            beginner = await self.client.get(f"/{lang}/learn-chinese/")
            ai = await self.client.get(f"/{lang}/ai-chinese-teacher/")
            for response in (hsk, beginner, ai):
                self.assertEqual(response.status_code, 200)
            for value in (device, "对不起", "duìbuqǐ", "没关系", "méi guānxi"):
                self.assertIn(value, hsk.text)
            for value in (tone, question, "妈", "马", "你学中文吗？"):
                self.assertIn(value, beginner.text)
            self.assertIn(order, ai.text)
        for path in ("/tj/learn-chinese/", "/tj/ai-chinese-teacher/"):
            self.assertIn("PWA барои iPhone", (await self.client.get(path)).text)

    async def test_localized_home_and_payment_copy_is_consistent(self):
        for path, first, device, manual, auto in (
            ("/ru/", "первый доступный урок", "PWA для iPhone", "Только при ручной оплате", "при автоматической"),
            ("/uz/", "birinchi mavjud dars", "iPhone uchun PWA", "Faqat qo‘lda to‘lovda", "avtomatik to‘lovda"),
            ("/tj/", "дарси аввали дастрас", "PWA барои iPhone", "Танҳо ҳангоми пардохти дастӣ", "ҳангоми пардохти худкор"),
        ):
            home = await self.client.get(path)
            self.assertEqual(home.status_code, 200)
            guide = await self.client.get(path + "guide/")
            self.assertIn(first, guide.text)
            self.assertIn(device, guide.text)
            locale = path.strip("/")
            self.assertTrue(Tags(home.text).find("a", href="/download?lang=" + locale))
            subscription = await self.client.get(path + "guide/subscription/")
            self.assertEqual(subscription.status_code, 200)
            self.assertIn(manual, subscription.text)
            self.assertIn(auto, subscription.text)
        root = await self.client.get("/")
        self.assertIn(PAGES["/"]["intro"], root.text)

    async def test_tajik_local_search_copy_is_truthful(self):
        hsk = await self.client.get("/tj/hsk/")
        beginner = await self.client.get("/tj/learn-chinese/")
        self.assertEqual(hsk.status_code, 200)
        self.assertEqual(beginner.status_code, 200)
        self.assertIn("Луғати забони хитоӣ ба тоҷикӣ", hsk.text)
        self.assertIn("你好", hsk.text)
        self.assertIn("Барнома барои омӯзиши забони хитоӣ", beginner.text)
        self.assertIn("Курси забони хитоӣ дар Душанбе — онлайн", beginner.text)
        self.assertIn("на маркази дарсҳои ҳузурӣ дар Душанбе", beginner.text)
        self.assertTrue(Tags(beginner.text).find("a", href="/download?lang=tj"))

    async def test_search_intent_copy_is_localized_and_preserves_exam_boundary(self):
        for lang, alphabet, boundary in (
            ("ru", "Китайский алфавит: иероглифы и пиньинь", "не заменяют официальный пробный экзамен HSK"),
            ("uz", "Xitoy tili alifbosi: pinyin va iyeroglif", "rasmiy HSK sinov imtihonining o‘rnini bosmaydi"),
            ("tj", "Алифбои забони хитоӣ: пинйин ва иероглиф", "ҷойи имтиҳони расмии озмоишии HSK-ро намегиранд"),
        ):
            beginner = await self.client.get(f"/{lang}/learn-chinese/")
            hsk = await self.client.get(f"/{lang}/hsk/")
            self.assertEqual(beginner.status_code, 200)
            self.assertEqual(hsk.status_code, 200)
            self.assertIn(alphabet, beginner.text)
            self.assertIn(boundary, hsk.text)
            self.assertIn("N1–N3", hsk.text)

    def test_shared_course_projection_does_not_expose_extra_fields(self):
        from app.services.course_sales_preview import sales_value_projection
        raw = json.loads(Path("app/static/course_v3_data/hsk1/lesson_03.json").read_text(encoding="utf-8"))
        raw["private_marker"] = "never publish"
        raw["outcome"]["can_do"][0]["private_marker"] = "never publish"
        result = sales_value_projection(raw)
        self.assertIsNotNone(result)
        self.assertNotIn("private_marker", json.dumps(result))
        self.assertEqual(set(result), {"outcome", "next_outcome_preview"})
        del raw["outcome"]["can_do"][0]["translation"]["tj"]
        self.assertIsNone(sales_value_projection(raw))

    async def test_english_reference_is_public_without_new_learner_locale(self):
        from app.public_site.content import REFERENCE_PAGES
        path = "/knowledge/"
        response = await self.client.get(path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-language"], "en")
        html = response.text
        parsed = Tags(html)
        self.assertEqual(parsed.find("html")[0]["lang"], "en")
        self.assertEqual(len(parsed.find("h1")), 1)
        self.assertEqual(parsed.find("link", rel="canonical")[0]["href"], ORIGIN + path)
        self.assertFalse(any("hreflang" in t for t in parsed.find("link")))
        self.assertIn(path, SITEMAP_PATHS)
        self.assertNotIn(path, PAGES)
        self.assertNotIn("en", HOME_PATHS)
        for section_id, title, body in REFERENCE_PAGES[path]["sections"]:
            self.assertTrue(parsed.find("section", id=section_id))
            self.assertTrue(parsed.find("a", href="#" + section_id))
        self.assertNotIn("telegram-web-app.js", html)
        self.assertNotIn("language-switch", html)
        self.assertIn("N1–N3", html)
        self.assertEqual((await self.client.head(path)).content, b"")
        self.assertEqual((await self.client.get(path + "private")).status_code, 404)
        self.assertEqual((await self.client.get("/go/telegram?page=/knowledge/")).status_code, 400)
        for locale in ("ru", "uz", "tj"):
            home = (await self.client.get(f"/{locale}/")).text
            self.assertTrue(Tags(home).find("a", href=path))
            self.assertNotIn('hreflang="en"', home)
        robots = (await self.client.get("/robots.txt")).text
        for agent in ("*", "Googlebot", "Bingbot", "OAI-SearchBot"):
            self.assertTrue(allowed(robots, agent, path))
            self.assertFalse(allowed(robots, agent, path + "private"))
        self.assertIn(path, (await self.client.get("/llms.txt")).text)

    async def test_news_and_release_notes_index_only_populated_pages(self):
        from app.public_site.content import NEWS_PATHS, REFERENCE_PAGES
        robots = (await self.client.get("/robots.txt")).text
        sitemap = (await self.client.get("/sitemap.xml")).text
        for lang, path in NEWS_PATHS.items():
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["content-language"], lang)
            noindex = REFERENCE_PAGES[path]["noindex"]
            self.assertEqual(Tags(response.text).find("meta", name="robots")[0]["content"],
                             "noindex,follow" if noindex else "index,follow")
            self.assertEqual(Tags(response.text).find("link", rel="canonical")[0]["href"], ORIGIN + path)
            self.assertEqual(path in SITEMAP_PATHS, not noindex)
            self.assertEqual(ORIGIN + path + "</loc>" in sitemap, not noindex)
            self.assertTrue(allowed(robots, "Googlebot", path))
            self.assertFalse(allowed(robots, "Googlebot", path + "private"))
            self.assertEqual((await self.client.get(path + "private")).status_code, 404)
            self.assertEqual((await self.client.head(path)).content, b"")
        for locale, lang in (("ru", "ru"), ("uz", "uz"), ("tj", "tg")):
            home = (await self.client.get(f"/{locale}/")).text
            self.assertTrue(Tags(home).find("a", href=NEWS_PATHS[lang]))

    async def test_verified_initial_minor_notes_remain_website_only(self):
        from app.public_site.content import PUBLIC_RELEASES, NEWS_PATHS, REFERENCE_PAGES
        expected = {
            "iphone-pwa-repeat-launch": "2026-12-11",
            "russian-exercise-corrections": "2026-12-08",
            "teacher-greeting-russian-exercise": "2026-12-08",
        }
        initial = {r["id"]: r for r in PUBLIC_RELEASES if r["id"] in expected}
        self.assertEqual(set(initial), set(expected))
        html = (await self.client.get(NEWS_PATHS["en"])).text
        for release_id, day in expected.items():
            record = initial[release_id]
            self.assertEqual(record["date"], day)
            self.assertEqual(record["kind"], "minor")
            self.assertEqual(set(record["copy"]), {"en"})
            self.assertIn(record["copy"]["en"]["title"], html)
            self.assertTrue(Tags(html).find("a", href=record["source_url"]))
            for lang in ("ru", "uz", "tg"):
                self.assertFalse(any(entry["id"] == release_id
                                     for entry in REFERENCE_PAGES[NEWS_PATHS[lang]]["entries"]))
                path = NEWS_PATHS[lang] + day + "-" + release_id + "/"
                self.assertNotIn(path, SITEMAP_PATHS)
        self.assertIn(NEWS_PATHS["en"], SITEMAP_PATHS)

    async def test_verified_google_play_news_is_localized_and_indexable(self):
        from app.public_site.content import PUBLIC_RELEASES, NEWS_PATHS
        record = next(r for r in PUBLIC_RELEASES
                      if r["id"] == "hsk-ai-google-play-first-public-release-66")
        self.assertEqual(record["version"], "1.7.35")
        self.assertEqual(record["kind"], "major")
        for lang in ("ru", "uz", "tg"):
            path = NEWS_PATHS[lang] + record["date"] + "-" + record["id"] + "/"
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 200)
            parsed = Tags(response.text)
            self.assertTrue(parsed.find("a", href=record["source_url"]))
            self.assertTrue(parsed.find("details", **{"class": "mobile-nav"}))
            self.assertTrue(parsed.find("a", **{"data-site-lang": lang, "href": path}))
            self.assertFalse(any("/go/telegram?page=" in link.get("href", "")
                                 for link in parsed.find("a")))
            self.assertNotIn(f'<h2>{record["copy"][lang]["title"]}</h2>', response.text)
            self.assertEqual(parsed.find("link", rel="canonical")[0]["href"], ORIGIN + path)
            self.assertEqual({a["hreflang"] for a in parsed.find("link", rel="alternate") if "hreflang" in a}, {"ru", "uz", "tg"})
            self.assertIn(path, SITEMAP_PATHS)
            tagged = Tags((await self.client.get(path + "?utm_source=instagram")).text)
            self.assertTrue(tagged.find("a", **{"data-site-lang": lang,
                                               "href": path + "?utm_source=instagram"}))

    def test_release_catalog_localization_dedupe_and_public_corrections(self):
        from copy import deepcopy
        from app.public_site.content import build_release_pages, NEWS_PATHS
        # Synthetic fixture only: never part of PUBLIC_RELEASES or published routes.
        record = {
            "id": "test-update", "date": "2026-01-01", "kind": "major",
            "version": "test", "platform": "test", "source_url": "https://example.com/release",
            "copy": {lang: {"title": "test " + lang, "summary": "summary", "body": "body"}
                     for lang in ("ru", "uz", "tg")},
            "corrections": [{"date": "2026-01-02", "copy": {lang: "correction" for lang in ("ru", "uz", "tg")}}],
        }
        pages = build_release_pages([record])
        for lang in ("ru", "uz", "tg"):
            path = NEWS_PATHS[lang] + "2026-01-01-test-update/"
            self.assertEqual(pages[path]["alternates"][lang], path)
            self.assertEqual(set(pages[path]["alternates"]), {"ru", "uz", "tg"})
            self.assertEqual(pages[path]["corrections"], [("2026-01-02", "correction")])
            self.assertFalse(pages[NEWS_PATHS[lang]]["noindex"])
        self.assertTrue(pages["/release-notes/"]["noindex"])
        with self.assertRaises(ValueError):
            build_release_pages([record, record])
        missing = deepcopy(record)
        del missing["copy"]["tg"]
        with self.assertRaises(ValueError):
            build_release_pages([missing])
        minor = dict(record, id="minor-update", kind="minor", corrections=[],
                     copy={"en": {"title": "minor", "summary": "summary", "body": "body"}})
        pages = build_release_pages([minor])
        self.assertFalse(pages["/release-notes/"]["noindex"])
        self.assertEqual(len(pages["/release-notes/"]["entries"]), 1)
        self.assertEqual(len(pages), 4)
        store = dict(record, source_url="https://play.google.com/store/apps/details?id=com.pomp.hskai")
        self.assertIn(NEWS_PATHS["uz"] + "2026-01-01-test-update/", build_release_pages([store]))
        for invalid in (
            "https://play.google.com/store/apps/details?id=another.package",
            store["source_url"] + "&token=private",
            store["source_url"].replace("play.google.com", "play.google.com.invalid"),
            "https://user:password@play.google.com/store/apps/details?id=com.pomp.hskai",
            "https://example.com/release?token=private",
        ):
            with self.subTest(source_url=invalid), self.assertRaises(ValueError):
                build_release_pages([dict(store, source_url=invalid)])

    async def test_branded_homepage_is_distinct_and_canonical(self):
        home = await self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertEqual(Tags(home.text).find("html")[0]["lang"], "ru")
        self.assertIn("HSK AI — официальный сайт приложения", home.text)
        self.assertIn("Это самостоятельный образовательный продукт", (await self.client.get("/ru/guide/")).text)
        self.assertIn('rel="canonical" href="' + ORIGIN + '/"', home.text)
        self.assertNotIn("telegram-chinese-bot-production.up.railway.app", home.text)
        site = json.loads(re.search(
            r'<script type="application/ld\+json">(.*?)</script>',
            home.text, re.S,
        )[1])["@graph"]
        self.assertEqual(next(x for x in site if x["@type"] == "WebSite")["url"], ORIGIN + "/")

    def test_iphone_pwa_download_js_syntax_and_fallback_contract(self):
        import shutil
        import subprocess

        script_path = Path("app/static/desktop-download-page.js")
        script = script_path.read_text(encoding="utf-8")
        self.assertIn('button.href = pwaLaunchUrl();', script)
        self.assertIn('status.lastElementChild.textContent = localized.referralAndroidStatus;', script)
        self.assertIn('iosReferralLink.href = referralLinkFor("ios");', script)
        self.assertIn('url.searchParams.set("lang", state.language);', script)
        self.assertNotIn('button.href = referralCode ? referralLinkFor("ios") : BOT_URL;', script)
        if not shutil.which("node"):
            self.skipTest("Node.js not installed for JS syntax check")
        result = subprocess.run(
            ["node", "--check", str(script_path)],
            capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_mobile_menu_locale_labels_and_pwa_public_guide_copy(self):
        from app.public_site.content import NAV_LABELS, PAGES
        for lang, label in (("tg", "Меню"), ("ru", "Меню"), ("uz", "Menyu")):
            self.assertEqual(NAV_LABELS[lang]["more"], label)
        for locale in ("tj", "ru", "uz"):
            guide = PAGES[f"/{locale}/guide/"]
            faq = PAGES[f"/{locale}/guide/faq/"]
            self.assertTrue(any("Safari" in body and "PWA" in body
                                for _, body in guide["sections"]))
            self.assertTrue(any("Safari" in body and "PWA" in body
                                for _, body in faq["sections"]))

    async def test_start_button_opens_the_browser_sign_in_window(self):
        words = {"tg": "Ройгон оғоз кардан", "ru": "Начать бесплатно", "uz": "Bepul boshlash"}
        for language, code in (("tg", "tj"), ("ru", "ru"), ("uz", "uz")):
            for path in (HOME_PATHS[language], f"/{code}/hsk/", NEWS_PATHS[language]):
                with self.subTest(path=path):
                    html = (await self.client.get(path + "?utm_source=instagram&ref=secret")).text
                    link = (f'<a class="start-link" data-site-nav="start" href="/iphone-pwa?login=1&amp;lang={code}'
                            f'&amp;utm_source=instagram">{words[language]}</a>')
                    self.assertEqual(html.count(link), 1)
        download = Path("app/static/desktop-download.html").read_text(encoding="utf-8")
        self.assertIn('data-site-nav="start" data-nav-i18n="start" href="/iphone-pwa?login=1&amp;lang=ru"', download)

    async def test_panda_behind_the_hero_loads_only_on_the_home_page(self):
        script = "/public-assets/panda-scenes.js?v=1"
        for path in HOME_PATHS.values():
            html = (await self.client.get(path)).text
            self.assertLess(html.index(script), html.index("/public-assets/media.js"))
        self.assertNotIn(script, (await self.client.get("/ru/hsk/")).text)
        served = await self.client.get(script)
        self.assertEqual(served.status_code, 200)
        self.assertIn("HSKPandaScenes", served.text)

    async def test_product_first_header_language_and_download_contract(self):
        # Content remains crawlable without JavaScript, with one URL per locale.
        for language, url_code in (("tg", "tj"), ("ru", "ru"), ("uz", "uz")):
            response = await self.client.get(HOME_PATHS[language] + "?utm_source=instagram")
            html = response.text
            self.assertEqual(html.count('class="platform-actions"'), 2)
            for platform in ("android", "ios"):
                href = f"/download?lang={url_code}&platform={platform}&utm_source=instagram"
                self.assertEqual(len(Tags(html).find("a", href=href)), 2)
            self.assertEqual(re.findall('data-media-slot="(.*?)"', html), ["hero", "path", "lesson", "ai"])
            self.assertNotIn("topic-card", html)
            self.assertIn('<details class="language-switch">', html)
            self.assertIn('<details class="mobile-nav">', html)
            self.assertIn('class="mobile-nav-links"', html)
            self.assertIn('data-site-nav="features"', html)
            self.assertIn('data-site-nav="download"', html)
            self.assertIn("lang=" + url_code, html)
            self.assertIn("/download?lang=" + url_code, html)
            self.assertIn("utm_source=instagram", html)
            self.assertNotIn('class="example"', html)
            self.assertIn('/public-assets/language.js', html)
        # Shared header is present on the existing installer page as well.
        download = Path("app/static/desktop-download.html").read_text(encoding="utf-8")
        self.assertIn('data-site-nav="courses"', download)
        self.assertIn('data-site-nav="features"', download)
        self.assertIn('data-site-selected-lang', download)
        self.assertIn('<details class="mobile-nav">', download)
        self.assertIn('data-ios-install', download)
        self.assertIn('/assets/onboarding/iphone-home-screen.mp4', download)
        self.assertIn("PWA для iPhone", download)
        self.assertIn("Safari", download)
        self.assertIn('/public-assets/navigation.css', download)
        self.assertIn('/public-assets/language.js', download)
        script = Path("app/static/desktop-download-page.js").read_text(encoding="utf-8")
        self.assertIn("HSKSiteLanguage.get()", script)
        self.assertIn("HSKSiteLanguage.set(state.language)", script)
        self.assertIn('nextUrl.searchParams.set("lang", language)', script)

    async def test_only_selected_local_media_within_transfer_budget(self):
        for locale in ("tg", "uz", "ru"):
            prefix = f"/public-assets/product-{locale}-"
            html = (await self.client.get(HOME_PATHS[locale])).text
            self.assertEqual(html.count("<video "), 1)
            self.assertNotIn(" controls ", html)
            self.assertEqual(set(re.findall(r"/public-assets/product-(..)-", html)), {locale})
            for slot in ("hero", "path", "lesson", "ai"):
                poster = await self.client.get(prefix + slot + ".webp")
                self.assertEqual(poster.headers["content-type"], "image/webp")
                self.assertEqual(poster.content[8:12], b"WEBP")
                self.assertLessEqual(len(poster.content), 80_000)
            clip = prefix + "hero.mp4"
            meta = await self.client.head(clip)
            self.assertEqual(meta.headers["content-type"], "video/mp4")
            self.assertLessEqual(int(meta.headers["content-length"]), 1_000_000)
            chunk = await self.client.get(clip, headers={"Range": "bytes=0-31"})
            self.assertEqual(chunk.status_code, 206)
            self.assertEqual(chunk.content[4:8], b"ftyp")
        self.assertEqual((await self.client.get("/public-assets/product-en-hero.mp4")).status_code, 404)

    async def test_sitemap_and_robots_private_boundaries(self):
        response = await self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        urls = ElementTree.fromstring(response.content).findall("{*}url/{*}loc")
        self.assertEqual([u.text for u in urls], [ORIGIN + path for path in SITEMAP_PATHS])
        self.assertNotIn("lastmod", response.text)
        self.assertIn(GOOGLE_SIGNIN_RU_CANONICAL, SITEMAP_PATHS)
        self.assertNotIn(GOOGLE_SIGNIN_RU_ALIAS, SITEMAP_PATHS)
        robots = await self.client.get("/robots.txt")
        self.assertEqual(robots.status_code, 200)
        self.assertIn(f"Sitemap: {ORIGIN}/sitemap.xml", robots.text)
        for agent in ("*", "Googlebot", "Bingbot", "OAI-SearchBot"):
            for path in PAGES:
                self.assertTrue(allowed(robots.text, agent, path))
                self.assertTrue(allowed(robots.text, agent, path + "?utm_source=x"))
            for path in GOOGLE_SIGNIN_PRIVACY_PAGES:
                self.assertTrue(allowed(robots.text, agent, path))
                self.assertTrue(allowed(robots.text, agent, path + "?utm_source=x"))
            for download_path in (DOWNLOAD_PATH, "/apps", "/desktop-download", "/desktop-download.html"):
                self.assertTrue(allowed(robots.text, agent, download_path), (agent, download_path))
                self.assertTrue(allowed(robots.text, agent, download_path + "?lang=uz"), (agent, download_path))
                self.assertFalse(allowed(robots.text, agent, download_path + "/private"), (agent, download_path))
            for alias in ("/apps", "/desktop-download", "/desktop-download.html"):
                self.assertNotIn(alias, SITEMAP_PATHS)
            for path in ("/admin.html", "/api/v3/map", "/subscription.html", "/payments/x", "/course-v3.html",
                         "/course-v3", "/course_v3_data/hsk1.json", "/uploads/private", "/docs", "/openapi.json",
                         "/go/telegram", "/tj/private", "/future-private"):
                self.assertFalse(allowed(robots.text, agent, path), (agent, path))
            self.assertTrue(allowed(robots.text, agent, "/public-assets/site.css"))
            self.assertTrue(allowed(robots.text, agent, "/desktop-download?lang=uz"))
            self.assertTrue(allowed(robots.text, agent, "/desktop-download.html"))
            self.assertTrue(allowed(robots.text, agent, "/assets/hsk-ai-cover.webp"))
            self.assertTrue(allowed(robots.text, agent, "/google4575dc78c69e5824.html"))
            self.assertTrue(allowed(robots.text, agent, "/account-deletion"))

        verification = await self.client.get("/google4575dc78c69e5824.html")
        self.assertEqual(verification.status_code, 200)
        self.assertEqual(
            verification.text,
            "google-site-verification: google4575dc78c69e5824.html",
        )

    async def test_russian_home_is_one_page_for_search(self):
        root = (await self.client.get("/")).text
        alias = await self.client.get(HOME_RU_ALIAS)
        main = re.compile(r"<main.*?</main>", re.S)
        self.assertEqual(alias.status_code, 200)
        self.assertEqual(main.search(root)[0], main.search(alias.text)[0])
        # Learners still switch to Russian through /ru/: the root sends a
        # visitor with a remembered language to that language.
        self.assertTrue(Tags(root).find("a", href=HOME_RU_ALIAS))
        self.assertNotIn(HOME_RU_ALIAS, SITEMAP_PATHS)
        self.assertIn(HOME_RU_CANONICAL, SITEMAP_PATHS)
        for path in ("/", "/ru/", "/uz/", "/tj/"):
            links = {t["hreflang"]: t["href"] for t in Tags((await self.client.get(path)).text).find("link", rel="alternate")
                     if "hreflang" in t}
            self.assertEqual(links, {"ru": ORIGIN + "/", "x-default": ORIGIN + "/",
                                     "uz": ORIGIN + "/uz/", "tg": ORIGIN + "/tj/"}, path)

    async def test_crawlers_may_load_every_page_file(self):
        # A page rule is not enough: Google draws the page with its own CSS and
        # JS, and those carry a ?v= key that an exact "$" rule does not match.
        robots = (await self.client.get("/robots.txt")).text
        pages = {path: (await self.client.get(path)).text for path in (*PAGES, *REFERENCE_PAGES)}
        pages[DOWNLOAD_PATH] = Path("app/static/desktop-download.html").read_text(encoding="utf-8")
        for path, html in pages.items():
            tags = Tags(html)
            files = [t["href"] for t in tags.find("link", rel="stylesheet")]
            files += [t["src"] for name in ("script", "img", "source") for t in tags.find(name) if t.get("src")]
            files = [f for f in files if f.startswith("/")]
            self.assertTrue(files, path)
            for agent in ("*", "Googlebot", "Bingbot", "OAI-SearchBot"):
                for file in files:
                    self.assertTrue(allowed(robots, agent, file), (path, agent, file))
        for closed in ("/course_v3_data/hsk1.json", "/course_v3_data/hsk1.json?v=1",
                       "/course_v3_data/course-quests.js?v=1", "/course_v3_data/"):
            self.assertFalse(allowed(robots, "Googlebot", closed), closed)

    async def test_address_without_final_slash_leads_to_the_page(self):
        robots = (await self.client.get("/robots.txt")).text
        for path in (*PAGES, *REFERENCE_PAGES, *GOOGLE_SIGNIN_PRIVACY_PAGES):
            if path == "/":
                continue
            short = path.rstrip("/")
            for method in ("GET", "HEAD"):
                moved = await self.client.request(method, short + "?utm_source=instagram&lang=uz")
                self.assertEqual(moved.status_code, 301, short)
                self.assertEqual(moved.headers["location"], path + "?utm_source=instagram&lang=uz")
                self.assertEqual(moved.headers["cache-control"], "public, max-age=300")
            self.assertEqual((await self.client.get(short)).headers["location"], path)
            for agent in ("*", "Googlebot", "Bingbot", "OAI-SearchBot"):
                self.assertTrue(allowed(robots, agent, short), (agent, short))
                self.assertTrue(allowed(robots, agent, short + "?utm_source=x"), (agent, short))
                self.assertFalse(allowed(robots, agent, short + "private"), (agent, short))
        self.assertEqual((await self.client.post("/uz")).status_code, 405)

    async def test_hsk_ai_brand_identity_and_verified_official_links(self):
        from app.public_site.render import BOT_URL, NEWS_URL, SUPPORT_URL, OFFICIAL_SOCIAL_LINKS

        for path in ("/", "/tj/", "/ru/", "/uz/"):
            page = await self.client.get(path)
            self.assertEqual(page.status_code, 200)
            self.assertTrue(PAGES[path]["title"].startswith("HSK AI"), path)
            self.assertIn(f'<h1>{PAGES[path]["h1"]}</h1>', page.text)
            self.assertIn('name="application-name" content="HSK AI"', page.text)
            self.assertIn('class="official-footer-links"', page.text)
            self.assertIn(SUPPORT_URL, page.text)
            self.assertIn(NEWS_URL, page.text)
            self.assertIn("/iphone-pwa", page.text)
            graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page.text, re.S)[1])["@graph"]
            org = next(node for node in graph if node["@type"] == "Organization")
            self.assertEqual(org["name"], "HSK AI")
            self.assertIn(BOT_URL, org["sameAs"])
            self.assertIn(NEWS_URL, org["sameAs"])
            self.assertEqual({url for _, url in OFFICIAL_SOCIAL_LINKS},
                             set(org["sameAs"]) - {BOT_URL})
            self.assertEqual(org["contactPoint"][0]["url"], SUPPORT_URL)

        for path in ("/tj/guide/faq/", "/ru/guide/faq/", "/uz/guide/faq/"):
            page = await self.client.get(path)
            self.assertIn("HSK AI", page.text)
            self.assertIn(SUPPORT_URL, page.text)
        download_source = Path("app/static/desktop-download.html").read_text(encoding="utf-8")
        self.assertIn('class="official-footer-links"', download_source)
        self.assertIn(SUPPORT_URL, download_source)
        self.assertIn(NEWS_URL, download_source)
        self.assertIn("https://facebook.com/1159152280609531", download_source)
        # Keep the static download footer and shared canonical brand identity in sync.
        download_links = {a.get("href") for a in Tags(download_source).find("a")}
        self.assertTrue({url for _, url in OFFICIAL_SOCIAL_LINKS}.issubset(download_links))
        for old_url, verified_url in (
            ("https://www.instagram.com/hskai.apptj/", "https://instagram.com/hskai.tj"),
            ("https://www.tiktok.com/@hskai.ru", "https://tiktok.com/@hskai.tj"),
            ("https://www.youtube.com/@hskaiapp-tj", "https://youtube.com/@hskai-tj"),
        ):
            self.assertIn(verified_url, dict(OFFICIAL_SOCIAL_LINKS).values())
            self.assertIn(verified_url, download_links)
            self.assertNotIn(old_url, dict(OFFICIAL_SOCIAL_LINKS).values())
            self.assertNotIn(old_url, download_links)
        privacy = await self.client.get("/privacy")
        self.assertIn(SUPPORT_URL, privacy.text)
        self.assertNotIn('href="' + BOT_URL + '"', privacy.text)

    async def test_every_legal_and_account_page_is_linked(self):
        legal_paths = ("/privacy", "/privacy#security", "/terms", "/account-deletion")
        google_by_lang = {
            "/": GOOGLE_SIGNIN_RU_CANONICAL,
            "/tj/": "/privacy/google-sign-in/tj/",
            "/ru/": GOOGLE_SIGNIN_RU_CANONICAL,
            "/uz/": "/privacy/google-sign-in/uz/",
        }
        for path, google in google_by_lang.items():
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 200)
            for expected in (*legal_paths, google):
                with self.subTest(page=path, legal=expected):
                    self.assertIn(f'href="{expected}"', response.text)

        download = Path("app/static/desktop-download.html").read_text(encoding="utf-8")
        for expected in (*legal_paths, "/privacy/google-sign-in/"):
            self.assertIn(f'href="{expected}"', download)

        privacy = await self.client.get("/privacy")
        self.assertEqual(privacy.status_code, 200)
        self.assertIn('<h2 id="security">Security</h2>', privacy.text)
        terms = await self.client.get("/terms")
        deletion = await self.client.get("/account-deletion")
        self.assertEqual(terms.status_code, 200)
        self.assertEqual(deletion.status_code, 200)
        for page in (privacy, terms, deletion):
            for expected in ("/privacy", "/privacy#security", "/privacy/google-sign-in/", "https://t.me/hskai_support_bot"):
                with self.subTest(url=page.url.path, link=expected):
                    self.assertIn(f'href="{expected}"', page.text)
        self.assertIn("/terms", SITEMAP_PATHS)
        sitemap = await self.client.get("/sitemap.xml")
        self.assertIn(f"<loc>{ORIGIN}/terms</loc>", sitemap.text)

    async def test_russian_first_visit_and_ai_readable_public_inventory(self):
        default = await self.client.get("/")
        self.assertEqual(default.status_code, 200)
        self.assertEqual(default.headers["content-language"], "ru")
        self.assertEqual(Tags(default.text).find("html")[0]["lang"], "ru")
        self.assertIn("HSK AI — официальный сайт приложения", default.text)
        self.assertIn('<link rel="canonical" href="' + ORIGIN + '/">', default.text)
        self.assertIn('href="/llms.txt"', default.text)
        self.assertIn("Удаление аккаунта", default.text)
        self.assertIn("Конфиденциальность", default.text)

        for path, lang in (("/tj/", "tg"), ("/ru/", "ru"), ("/uz/", "uz")):
            response = await self.client.get(path)
            self.assertEqual(response.headers["content-language"], lang)
            self.assertIn("<h1>", response.text)
            self.assertIn('<nav class="official-footer-links"', response.text)

        policy = await self.client.get("/privacy/google-sign-in/")
        self.assertEqual(policy.headers["content-language"], "ru")
        self.assertIn("Вход через Google", policy.text)
        uz_policy = await self.client.get("/privacy/google-sign-in/uz/")
        self.assertEqual(uz_policy.headers["content-language"], "uz")
        self.assertIn("Google bilan kirish", uz_policy.text)

        inventory = await self.client.get("/llms.txt")
        self.assertEqual(inventory.status_code, 200)
        self.assertTrue(inventory.headers["content-type"].startswith("text/plain"))
        for expected in ("/ru/", "/tj/", "/uz/", "/download", "/privacy",
                         "/account-deletion", "/terms", "/privacy/google-sign-in/",
                         "https://t.me/hskai_support_bot"):
            self.assertIn(expected, inventory.text)
        for denied in ("telegram_user_id", "BOT_TOKEN", "/api/admin/"):
            self.assertNotIn(denied, inventory.text)
        robots = (await self.client.get("/robots.txt")).text
        self.assertTrue(allowed(robots, "OAI-SearchBot", "/llms.txt"))
        self.assertFalse(allowed(robots, "OAI-SearchBot", "/course-v3.html"))

        download_source = Path("app/static/desktop-download.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="ru">', download_source)
        self.assertIn('href="/download?lang=ru"', download_source)
        self.assertIn("Скачать HSK AI", download_source)
        self.assertIn('href="/llms.txt"', download_source)
        shared = Path("app/static/public-site-language.js").read_text(encoding="utf-8")
        self.assertIn('updateLinks(current || read() || "ru")', shared)
        installer = Path("app/static/desktop-download-page.js").read_text(encoding="utf-8")
        self.assertIn('return "ru";', installer)

    def test_public_download_has_absolute_russian_hreflang(self):
        # Test the pure metadata helper without importing app.main or touching
        # Telegram, the database, Railway or an application startup hook.
        import ast

        main_source = Path("app/main.py").read_text(encoding="utf-8")
        helper = next(
            item for item in ast.parse(main_source).body
            if isinstance(item, ast.FunctionDef)
            and item.name == "_absolute_download_seo_urls"
        )
        namespace = {}
        exec(compile(ast.Module(body=[helper], type_ignores=[]),
                     "app/main.py", "exec"), namespace)

        html = Path("app/static/desktop-download.html").read_text(encoding="utf-8")
        self.assertIn('<link rel="alternate" hreflang="ru" href="/download">', html)
        rendered = namespace["_absolute_download_seo_urls"](html, "https://hskai.app")
        for metadata in (
            '<link rel="canonical" href="https://hskai.app/download">',
            '<link rel="alternate" hreflang="ru" href="https://hskai.app/download">',
            '<meta property="og:url" content="https://hskai.app/download">',
        ):
            self.assertIn(metadata, rendered)
        self.assertNotIn('hreflang="uz" href="/download"', rendered)

    async def test_r2_confirmed_standard_prices_and_limits_are_public(self):
        # R2 hsk-ai-support-kb/knowledge/subscriptions.json, owner-verified
        # 2026-11-07. Publish standard data, not a guaranteed user checkout quote.
        standard_prices = (
            "3.15", "7.49", "19.44", "¥19", "¥49", "¥149",
            "7.90", "19.00", "34.90", "64.90",
        )
        for lang in ("ru", "tj", "uz"):
            with self.subTest(language=lang):
                guide = await self.client.get(f"/{lang}/guide/subscription/")
                faq = await self.client.get(f"/{lang}/guide/faq/")
                self.assertEqual(guide.status_code, 200)
                self.assertEqual(faq.status_code, 200)
                for html in (guide.text, faq.text):
                    for price in standard_prices:
                        self.assertIn(price, html)
                    self.assertIn("1.50", html)
                    self.assertIn("2026", html)
                    self.assertIn("5", html)
                    self.assertIn("20", html)
                    self.assertIn("Google Play", html)
                # The FAQ's standard prices are real source data, not placeholders.
                self.assertNotIn("Не используйте цену с этой страницы", faq.text)
                self.assertNotIn("не считайте их безлимитными", guide.text)
                self.assertNotIn("avtomatik tarzda cheksiz hisoblanmaydi", guide.text)
                self.assertNotIn("худкор бемаҳдуд нестанд", guide.text)
                self.assertNotIn("Bu sahifadagi matnni joriy narx deb qabul qilmang", faq.text)
                self.assertNotIn("Нархи дар ин саҳифа навишташуда ҳисобида нашавад", faq.text)

        index = await self.client.get("/llms.txt")
        self.assertEqual(index.status_code, 200)
        self.assertIn("## Стандартные цены Pro", index.text)
        self.assertIn("Основное название бренда: HSK AI", index.text)
        for spelling in ("HSKAI", "HSK-AI", "HSK Ai", "HSK AI App", "hskai.app"):
            self.assertIn(spelling, index.text)
        self.assertIn("## Стандартные лимиты Free", index.text)
        self.assertIn("## Pro Trial и ограничения", index.text)
        self.assertIn("USD 1.50", index.text)
        self.assertIn("все прочие квоты действий Trial безлимитны", index.text)
        for price in standard_prices:
            self.assertIn(price, index.text)

    async def test_llms_directory_matches_localized_public_catalog(self):
        response = await self.client.get("/llms.txt")
        self.assertEqual(response.status_code, 200)
        lines = response.text.splitlines()
        for path, page in {**PAGES, **REFERENCE_PAGES}.items():
            with self.subTest(path=path):
                entry = f"- {page['title']}: {ORIGIN}{path}"
                if page.get("noindex"):
                    self.assertNotIn(entry, lines)
                    self.assertFalse(any(line.endswith(f": {ORIGIN}{path}") for line in lines))
                else:
                    self.assertEqual(lines.count(entry), 1)
                    self.assertIn(canonical_path(path), SITEMAP_PATHS)
        for lang in ("ru", "uz", "tj"):
            for suffix in ("hsk/", "learn-chinese/", "ai-chinese-teacher/"):
                self.assertTrue(any(line.endswith(f": {ORIGIN}/{lang}/{suffix}") for line in lines))
        for private_path in ("/course-v3.html", "/admin.html", "/api/admin/"):
            self.assertNotIn(ORIGIN + private_path, response.text)

    async def test_play_pro_help_prefers_browser_pwa_without_reinstall(self):
        # The user-facing guidance and the AI-readable source must agree.
        cases = {
            "tg": ("/tj/guide/subscription/", "/tj/guide/faq/",
                   "Обуна дар браузер (PWA)", "насб кардан"),
            "ru": ("/ru/guide/subscription/", "/ru/guide/faq/",
                   "Оформить Pro в браузере (PWA)", "устанавливать APK"),
            "uz": ("/uz/guide/subscription/", "/uz/guide/faq/",
                   "Brauzerda Pro olish (PWA)", "APK o‘rnatish"),
        }
        for lang, (guide_path, faq_path, label, no_install) in cases.items():
            with self.subTest(locale=lang):
                guide = await self.client.get(guide_path)
                faq = await self.client.get(faq_path)
                self.assertEqual(guide.status_code, 200)
                self.assertEqual(faq.status_code, 200)
                for html in (guide.text, faq.text):
                    self.assertIn("https://hskai.app/iphone-pwa", html)
                    self.assertIn("Google Play", html)
                    self.assertIn(no_install, html)
                offers = Tags(guide.text).find("a", **{"class": "install-link"})
                self.assertEqual([link["href"] for link in offers], [
                    f"/iphone-pwa?lang={guide_path.split('/')[1]}&intent={intent}" for intent in ("trial", "pro")
                ])

        ai_index = await self.client.get("/llms.txt")
        self.assertEqual(ai_index.status_code, 200)
        self.assertIn("## Как купить Pro, если в Google Play закончился лимит", ai_index.text)
        self.assertIn("https://hskai.app/iphone-pwa", ai_index.text.replace(ORIGIN, "https://hskai.app"))
        self.assertIn("добавлять PWA на главный экран не нужно", ai_index.text)
        self.assertIn("Удалять приложение из Google Play", ai_index.text)

    async def test_attribution_click_and_no_open_redirect(self):
        with self.assertLogs("uvicorn.error.public_analytics", level="INFO") as captured:
            response = await self.client.get("/tj/?utm_source=bing&utm_campaign=hsk&initData=SECRET")
            parsed = Tags(response.text)
            cta = parsed.find("a", **{"class": "cta"})[0]["href"]
            self.assertIn("utm_campaign=hsk", cta)
            nav = parsed.find("a", lang="ru")[0]["href"]
            self.assertIn("utm_source=bing", nav)
            response = await self.client.get(cta + "&url=https://evil.example")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["location"], "https://t.me/darsi_chini_bot")
        self.assertIn("noindex", response.headers["x-robots-tag"])
        logs = " ".join(captured.output)
        self.assertIn("landing_view", logs)
        self.assertIn("telegram_bot_cta_clicked", logs)
        self.assertIn('"utm_source":"bing"', logs)
        self.assertNotIn("SECRET", logs)
        self.assertEqual((await self.client.get("/go/telegram?page=/api/private")).status_code, 400)

    async def test_short_social_aliases_exact_routes_and_attribution(self):
        # Independent expected matrix, including RU default and Professional.
        expected = {}
        for slug, source in (("insta", "instagram"), ("tiktok", "tiktok"),
                             ("yt", "youtube"), ("fb", "facebook"),
                             ("threads", "threads"), ("tg", "telegram")):
            for suffix, locale in (("", "ru"), ("/tj", "tj"), ("/uz", "uz")):
                expected["/" + slug + suffix] = (source, locale, "main")
                if slug in ("insta", "tiktok"):
                    expected["/" + slug + suffix + "/pro"] = (source, locale, "pro")
        self.assertEqual(len(expected), 24)
        robots = (await self.client.get("/robots.txt")).text
        for path, (source, locale, group) in expected.items():
            for alias in (path, path + "/"):
                for method in ("GET", "HEAD"):
                    response = await self.client.request(method, alias, follow_redirects=False)
                    self.assertEqual(response.status_code, 302, (method, alias))
                    url = urlsplit(response.headers["location"])
                    self.assertEqual(url.path, DOWNLOAD_PATH)
                    self.assertEqual(url.netloc, urlsplit(ORIGIN).netloc)
                    self.assertEqual(parse_qs(url.query), {
                        "lang": [locale], "utm_source": [source], "utm_medium": ["social"],
                        "utm_term": [locale + "-" + group],
                    })
                    self.assertEqual(response.headers["cache-control"], "no-store")
                    self.assertEqual(response.headers["x-robots-tag"], "noindex")
                self.assertNotIn(alias, SITEMAP_PATHS)
                self.assertTrue(allowed(robots, "Googlebot", alias))
                self.assertFalse(allowed(robots, "Googlebot", alias.rstrip("/") + "/private"))
        response = await self.client.get(
            "/insta/tj/pro?lang=uz&utm_source=yt&source=yt&utm_medium=email"
            "&utm_term=wrong&utm_campaign=bio&utm_content=video-17"
            "&ref=SECRET&return=https://evil.example&initData=SECRET",
            follow_redirects=False,
        )
        self.assertEqual(parse_qs(urlsplit(response.headers["location"]).query), {
            "lang": ["tj"], "utm_source": ["instagram"], "utm_medium": ["social"],
            "utm_term": ["tj-pro"], "utm_campaign": ["bio"], "utm_content": ["video-17"],
        })
        duplicate = await self.client.get("/yt?utm_campaign=a&utm_campaign=b&utm_content=x&utm_content=y",
                                          follow_redirects=False)
        self.assertNotIn("utm_campaign", duplicate.headers["location"])
        self.assertNotIn("utm_content", duplicate.headers["location"])
        for path in ("/insta/ru", "/insta/pro/tj", "/fb/pro", "/yt/en", "/tg/private"):
            self.assertEqual((await self.client.get(path, follow_redirects=False)).status_code, 404, path)

    async def test_assets_and_unknown_paths(self):
        for path in ("site.css", "navigation.css", "language.js", "avatar.webp", "logo.png", "social-cover.webp"):
            r = await self.client.get("/public-assets/" + path)
            self.assertEqual(r.status_code, 200)
            self.assertTrue(r.content)
        self.assertEqual((await self.client.get("/public-assets/not-real.css")).status_code, 404)
        self.assertEqual((await self.client.get("/tj/not-a-page/")).status_code, 404)
        self.assertEqual((await self.client.get("/tj", follow_redirects=True)).status_code, 200)

    async def test_verification_optional_and_escaped(self):
        self.assertNotIn("google-site-verification", (await self.client.get("/")).text)
        cfg = settings(INDEXNOW_KEY="test-key-12345678", GOOGLE_SITE_VERIFICATION='token"><script>', BING_SITE_VERIFICATION="bing-token")
        app = FastAPI()
        app.include_router(create_public_site_router(settings_obj=cfg))
        async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
            html = (await client.get("/")).text
            self.assertNotIn('token"><script>', html)
            self.assertEqual(Tags(html).find("meta", name="msvalidate.01")[0]["content"], "bing-token")
            self.assertEqual((await client.get("/test-key-12345678.txt")).text, cfg.INDEXNOW_KEY)
            robots = (await client.get("/robots.txt")).text
            self.assertTrue(allowed(robots, "Bingbot", "/test-key-12345678.txt"))
        payload = indexnow_payload(cfg)
        self.assertEqual(payload["urlList"], [ORIGIN + p for p in SITEMAP_PATHS])
        self.assertEqual(payload["keyLocation"], ORIGIN + "/test-key-12345678.txt")
        with self.assertRaises(ValueError):
            indexnow_payload(settings())
        with self.assertRaises(ValueError):
            create_public_site_router(settings_obj=settings(INDEXNOW_KEY="../../evil"))

    async def test_google_search_console_file_is_exact_public_root_file(self):
        response = await self.client.get("/" + GOOGLE_VERIFICATION_FILENAME)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"google-site-verification: google4575dc78c69e5824.html")
        self.assertEqual(response.headers["content-type"], "text/html; charset=utf-8")
        self.assertNotIn("noindex", response.headers.get("x-robots-tag", "").lower())
        self.assertNotIn("authorization", response.headers)

    async def test_google_signin_privacy_pages_are_public_and_descriptive(self):
        for path, page in GOOGLE_SIGNIN_PRIVACY_PAGES.items():
            response = await self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
            parsed = Tags(response.text)
            self.assertEqual(parsed.find("html")[0]["lang"], page["lang"])
            canonical_path = GOOGLE_SIGNIN_RU_CANONICAL if path == GOOGLE_SIGNIN_RU_ALIAS else path
            self.assertEqual(parsed.find("link", rel="canonical")[0]["href"], ORIGIN + canonical_path)
            self.assertEqual({tag["hreflang"]: tag["href"] for tag in parsed.find("link", rel="alternate") if "hreflang" in tag}, {
                "ru": ORIGIN + GOOGLE_SIGNIN_RU_CANONICAL,
                "tg": ORIGIN + "/privacy/google-sign-in/tj/",
                "uz": ORIGIN + "/privacy/google-sign-in/uz/",
                "x-default": ORIGIN + GOOGLE_SIGNIN_RU_CANONICAL,
            })
            self.assertIn(page["h1"], response.text)
            self.assertIn("Google", response.text)
            self.assertNotIn("telegram-web-app.js", response.text)
            self.assertEqual(response.headers["content-language"], page["lang"])

    async def test_android_privacy_policy_is_public_and_review_ready(self):
        response = await self.client.get("/privacy")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("text/html"))
        self.assertEqual(response.headers["referrer-policy"], "no-referrer")
        self.assertNotIn("noindex", response.headers.get("x-robots-tag", "").lower())
        self.assertNotIn("authorization", response.headers)
        self.assertIn("HSK AI Privacy Policy", response.text)
        self.assertIn("Pomp HSK AI", response.text)
        self.assertIn("hskaiapp@gmail.com", response.text)
        for section in (
            "Information we collect and use",
            "Microphone, photos and notifications",
            "Service providers and sharing",
            "Security",
            "Retention and deletion",
            "Your choices and questions",
        ):
            self.assertIn(section, response.text)
        for disclosure in (
            "Google or Apple can create an account without Telegram",
            "Learning activity",
            "AI, images and speech",
            "Firebase Cloud Messaging",
            "automatically send technical error reports",
            "the error type and the place in our own app code where it happened",
            "After 30 days, account-linked reports no longer count toward affected-account totals",
            "or a backlog can delay deletion. Deleting your account also removes its reports",
            "30 days",
            "Approved payment and accounting records",
            'href="/account-deletion"',
        ):
            self.assertIn(disclosure, response.text)
        self.assertNotIn("telegram-web-app.js", response.text)
        self.assertIn("/privacy", SITEMAP_PATHS)

    async def test_account_and_purchase_guides_cover_provider_only_accounts(self):
        for locale in ("uz", "ru", "tj"):
            response = await self.client.get(f"/{locale}/guide/subscription/")
            self.assertEqual(response.status_code, 200)
            for name in ("Google", "Apple", "HSK 3.0", "Google Play", "Android", "desktop"):
                self.assertIn(name, response.text)
        policy = (await self.client.get("/privacy")).text
        terms = (await self.client.get("/terms")).text
        self.assertIn("Google or Apple can create an account without Telegram", policy)
        self.assertIn("Payments and invitations", policy)
        self.assertIn("while another remains available", policy)
        self.assertIn("independently of its sign-in method", terms)
        self.assertIn("current Google Play app has no purchase flow", terms)

    def test_config_and_attribution_safety(self):
        for bad in ("http://example.com", "https://user:pass@example.com", "https://example.com/a", "https://example.com/?x=1"):
            with self.assertRaises(ValueError):
                public_origin(settings(PUBLIC_SITE_URL=bad))
        self.assertEqual(public_origin(settings(PUBLIC_SITE_URL="", MINI_APP_BASE_URL=ORIGIN + "/course-v3.html")), ORIGIN)
        old_host = "https://telegram-chinese-bot-production.up.railway.app"
        self.assertEqual(public_origin(settings(
            PUBLIC_SITE_URL="", MINI_APP_BASE_URL=old_host + "/course-v3.html"
        )), "https://hskai.app")
        self.assertEqual(public_origin(settings(PUBLIC_SITE_URL=old_host)), "https://hskai.app")
        self.assertEqual(attribution({"token": "secret", "utm_source": "x" * 1000}), {"utm_source": "x" * 80})
        self.assertNotIn("\n", attribution({"source": "bad\nlog"})["source"])

    def test_main_wires_router_without_changing_health(self):
        from pathlib import Path
        import ast
        tree = ast.parse(Path("app/main.py").read_text())
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
        self.assertEqual(sum(isinstance(n.func, ast.Name) and n.func.id == "create_public_site_router" for n in calls), 1)


class IndexNowSubmissionTests(unittest.TestCase):
    def test_dry_run_never_creates_network_client_or_prints_key(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        from scripts.submit_indexnow import main
        output = StringIO()
        cfg = settings(INDEXNOW_KEY="test-key-12345678")
        with patch("scripts.submit_indexnow.Settings", return_value=cfg), patch("sys.argv", ["submit_indexnow"]), \
                patch("scripts.submit_indexnow.httpx.Client") as client, redirect_stdout(output):
            main()
        client.assert_not_called()
        self.assertNotIn(cfg.INDEXNOW_KEY, output.getvalue())
        self.assertIn(ORIGIN + "/tj/", output.getvalue())

    def test_submission_checks_ownership_and_posts_only_inventory(self):
        from unittest.mock import patch
        from scripts.submit_indexnow import main
        cfg = settings(INDEXNOW_KEY="test-key-12345678")
        with patch("scripts.submit_indexnow.Settings", return_value=cfg), patch("sys.argv", ["submit_indexnow", "--submit"]), \
                patch("scripts.submit_indexnow.httpx.Client") as factory:
            client = factory.return_value.__enter__.return_value
            client.get.return_value.status_code = 200
            client.get.return_value.text = "wrong-key"
            with self.assertRaises(ValueError):
                main()
            client.post.assert_not_called()
            client.get.return_value.text = cfg.INDEXNOW_KEY
            client.post.return_value.status_code = 202
            main()
            factory.assert_called_with(timeout=15, follow_redirects=False)
            client.post.assert_called_once_with("https://api.indexnow.org/indexnow", json=indexnow_payload(cfg))
