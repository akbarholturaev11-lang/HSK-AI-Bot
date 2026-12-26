# HSK AI public SEO — implementation and deployment report

Status: updated in the SEO branch; production deployment and search submission remain manual.

> **2026-10-18 documentation review (not a website deployment):** The original
> public pages, SEO titles and Telegram CTA described below are a 2026-09-20
> source/deployment snapshot. The next site direction is a multi-platform
> HSK AI **information and knowledge hub**, not a Telegram-bot-only landing
> page. Keep existing `/download` routes and crawler/security controls.
> Section D proposes metadata only; do not claim it has been deployed.

## A. Audit before implementation

- Backend: FastAPI in `app/main.py`; aiogram bot and DB/background jobs share its lifespan. No Flask server.
- Railway: `railway.toml` → `scripts/start.sh` → Alembic upgrade → Uvicorn; health check remains `/health`. Procfile also targets `app.main:app`.
- No root product landing, `/tj/`, `/ru/`, `/uz/`, robots, sitemap or IndexNow inventory existed in the isolated public router.
- Mini App HTML had a generic HSK AI title and interactive content; the existing desktop/download page now keeps crawler-readable release status and is the indexed download destination itself.
- Verified product evidence: `app/main.py` course/voice/practice routes, `app/static/course_v3_data/` HSK 1–4 materials and exams, `app/services/course_v3_dictionary.py` TJ/RU/UZ, `app/services/voice_practice_service.py`, `app/services/course_miniapp_analytics_service.py` progress. No fabricated student counts, ratings, results or certification claims.
- Authenticated learner analytics use the canonical HSK AI account; Mini App entry still requires verified Telegram `initData`. Public visitors remain anonymous server-log events and must not be inserted as fake learners. Native account and purchase copy follows `UNIVERSAL_NATIVE_ACCOUNTS.md`; email never merges accounts.
- Existing bot username helper defaults to `darsi_chini_bot`. Marketing CTA explicitly targets the user-requested `https://t.me/darsi_chini_bot` without adding a referral/start payload.
- `codex/local-ai` is checked out in another worktree. No branch was switched/reset and no unrelated work was modified.

## B. Implementation files

- `app/api/public_site.py`: isolated router, robots/sitemap, fixed-destination CTA redirect, bounded campaign logging, optional verification file, asset allowlist.
- `app/public_site/content.py`: public product pages, localized copy and the internal link to the real download page.
- `app/public_site/render.py`: escaped server HTML, canonical/hreflang, JSON-LD, social metadata and verification meta tags.
- `app/public_site/__init__.py`: package boundary.
- `app/static/public-site.css`: responsive public-page styling; existing Mini App CSS untouched.
- `app/main.py`: public router registration plus runtime absolute canonical/social URLs for the existing app-download page.
- `scripts/submit_indexnow.py`: dry-run-first, manually invoked IndexNow tool.
- `scripts/preview_public_site.py`: isolated preview without production bot/DB startup.
- `scripts/check_public_site_browser.py`: mobile/desktop/no-JS/CTA smoke.
- `tests/test_public_site.py`: route/HTML/crawler/tracking/config regression tests.
- `PROJECT_MEMORY.md`: important architecture and config note.
- `graphify-out/graph.json`, `graphify-out/GRAPH_REPORT.md`: regenerated code graph (may include other concurrently present workspace changes).
- `docs/SEO_DISCOVERABILITY.md`: this report and deployment runbook.

Existing brand avatar/cover are reused, not regenerated. No DB migration or payment/course/Telegram SDK changes.

## C. Public URLs

Set `PUBLIC_SITE_URL` to the final HTTPS origin, without path/query/trailing slash. If empty, the origin is derived from `MINI_APP_BASE_URL`, never from request Host headers.

Current repository default origin (configuration evidence, not a live deployment confirmation):
`https://telegram-chinese-bot-production.up.railway.app`

- `https://telegram-chinese-bot-production.up.railway.app/`
- `https://telegram-chinese-bot-production.up.railway.app/tj/`
- `https://telegram-chinese-bot-production.up.railway.app/ru/`
- `https://telegram-chinese-bot-production.up.railway.app/uz/`
- `https://telegram-chinese-bot-production.up.railway.app/download`
- `https://telegram-chinese-bot-production.up.railway.app/tj/hsk/`
- `https://telegram-chinese-bot-production.up.railway.app/tj/learn-chinese/`
- `https://telegram-chinese-bot-production.up.railway.app/tj/ai-chinese-teacher/`

Root is the Russian home page and the x-default alternate. `/tj/` and `/uz/` are its reciprocal variants. `/ru/` shows the same copy as the root and stays open because the language links need it (the root sends a visitor with a remembered language to that language), but its canonical, `hreflang="ru"` and `og:url` name the root, and it is not in the sitemap or IndexNow (2026-12-25). `/download` is the existing HSK AI Apps / Download page itself, not a separate explanatory landing page. Since 2026-12-25 it is the Russian version (and x-default) of three: `/uz/download/` and `/tj/download/` leave the server already translated by `app/public_site/download_page.py`, from the same page file, the `downloadPage.*` catalogue and `DOWNLOAD_PAGES` / `DOWNLOAD_PAGE_WORDS`. `/download?lang=uz|tj`, `/apps` and `/desktop-download` keep working for existing links, are served in the asked language and point their canonical to that language's address. Tajik uses ISO language code `tg`, while URLs retain requested `/tj/`. Intent guides are unique Tajik articles with self hreflang only; unrelated pages are not falsely marked as translations. No RU intent duplicates were needed.

### Search articles (pilot, 2026-12-25)

Three questions in three languages: `hsk-1-words`, `hsk-3-0-vs-2-0` and `bu-vs-mei` under `/uz/`, `/ru/` and `/tj/`. Copy lives in `localization/public_site/content.py` (`HSK1_TOPICS` and the `_article` pages). A section may carry a table: a string of course words, for which `render.py` takes pinyin and translation from `course_v3_data/hsk30-words.js`, or written rows with an optional header. `tests/test_public_site_articles.py` holds the word list to the course's first level (without the words the textbook marks as beyond the syllabus), the numbers to `research/hsk-3.0/`, and the three languages to one another. The date of the first worldwide HSK 3.0 exam (13 December 2026) is from the organiser's notice linked on the page; recheck that page before changing exam statements.

## D. Information-hub metadata — proposed, not yet deployed

The old page metadata described HSK AI mainly as a Telegram learning product.
It remains a historical 2026-09-20 source snapshot, **not** the target website
copy. The next public site leads with verified information about HSK levels,
curricula, vocabulary/dictionary, AI learning, platform availability and
documentation, grouped by category. Telegram bot/Mini App is one access method.

| Route | Proposed title | Proposed description |
|---|---|---|
| `/` | HSK AI — омӯзиши забони чинӣ ва дастурҳои HSK | Маълумоти равшан дар бораи курсҳои HSK, луғат, машқҳо, ёрдамчии AI ва барномаҳои Android/Desktop бо интихоби забон. |
| `/tj/` | HSK AI — омӯзиши забони чинӣ ва курсҳои HSK | Дарсҳои HSK, луғат, машқ, AI ва дастурҳои мобилӣ ё компютерӣ; роҳнамоҳои равшан ба тоҷикӣ. |
| `/ru/` | HSK AI — курсы китайского языка, словарь и практика | Курсы HSK, тренировка, словарь, AI-помощник и информация о приложениях для Android и компьютера. |
| `/uz/` | HSK AI — хитой тили курслари ва луғат | HSK дарслари, машқлар, луғат, AI ва мобил/компьютер иловалари ҳақида маълумот. |
| `/download` | HSK AI — расмий иловалар ва юклаб олиш | Android, macOS ва Windows учун мавжуд расмий версиялар, ўрнатиш тартиби ва хавфсизлик маълумотлари. |

Preserve existing distinct educational guides `/tj/hsk/`, `/tj/learn-chinese/`
and `/tj/ai-chinese-teacher/` as information-rich articles, not duplicated
promotional pages. Every future section needs grounded product information,
clear internal navigation, correct locale/hreflang and unique metadata.
Retain the current download page and its crawlable release status.

**Implementation gate:** This is documentation-only. Review product facts and
all locale variants, update `app/public_site/content.py`, rendering, schema,
browser and SEO tests **in a separate website task**. Do not claim new routes,
indexing, Google/AI visibility or deployment from these proposed strings.

## E. robots.txt

`GET /robots.txt` returns text/plain. Identical rules are applied to `*`, `Googlebot`, `Bingbot`, and `OAI-SearchBot`:

- `Disallow: /` as the default.
- Explicit exact-path allows for the public HTML pages and the real `/download` page, including their query variants.
- Allow `/public-assets/`, `/assets/`, `/desktop-download`, `/desktop-download.html`, `/robots.txt`, `/sitemap.xml` and the Google Search Console HTML file.
- The CSS, JS and two translation files `/download` draws itself with (`DOWNLOAD_PAGE_ASSETS`), with and without `?v=`. An exact `$` rule does not match a versioned address: until 2026-12-25 it left the page without styles and translations for crawlers. The rest of `/course_v3_data/` stays closed. `tests/test_public_site.py` reads the files from the page itself.
- Page addresses without the final slash (`/uz`, `/ru/hsk`): they answer 301 to the page and keep the query.
- Allow only the configured IndexNow ownership key file when enabled.
- `Sitemap: <PUBLIC_SITE_URL>/sitemap.xml`.

This excludes admin, APIs, payments/subscription, internal course data, Mini App, uploads, docs, CTA redirect and future unlisted paths. The interactive `/desktop-download?lang=uz` installer page is crawlable so search engines can see its canonical pointer, but it is not in the sitemap; `/download`, `/uz/download/` and `/tj/download/` are the indexed download pages. These are crawl preferences, not access control: existing auth is unchanged. If a private URL is already indexed, handle removal/noindex separately; robots disallow alone does not guarantee removal.

## F. sitemap.xml

`<PUBLIC_SITE_URL>/sitemap.xml` is built from `SITEMAP_PATHS`: the public product, article and legal pages plus the three app-download pages (`/download`, `/uz/download/`, `/tj/download/`), no query strings, redirects, duplicate `/ru/`, keys, admin, APIs, payments or Mini App. No artificial lastmod: content dates are not currently maintained. Add lastmod only when real editorial dates are tracked.

## G. Structured data and social previews

Every public router page: Organization, WebSite, SoftwareApplication (`applicationCategory: EducationalApplication`), WebPage. The app-download page (`/download`, `/desktop-download`, `/desktop-download.html`) renders per-platform SoftwareApplication JSON-LD only for platforms whose release service currently returns a real published link. `/tj/hsk/` additionally has four Course entities for the actual HSK 1–4 materials, anchored to visible sections.

Organization `sameAs` and application `installUrl` reference the Telegram bot; website URLs remain website URLs. No offers/prices, ratings/reviews, exam guarantees or invented durations. This describes the product; eligibility for Google rich results is not promised.

Every page has unique OG title/description/url, `og:type=website`, OG image, image alt, Twitter title/description/image and `summary_large_image`. Existing brand cover is served as `/public-assets/social-cover.webp` (square source; preview services may crop it).

## H. Telegram CTA tracking

- `GET` HTML requests emit `landing_view` (HEAD requests do not).
- A `GET /` carrying `utm_source` (or `source`) also increments an anonymous UTC-day counter for the normalized source bucket: Instagram, TikTok, YouTube, or other. The admin statistics panel shows the last 7 days, last 30 days, and all-time totals. The counter starts after migration `0109_public_site_traffic_daily` is deployed; previous log lines are not backfilled.
- `/go/telegram?page=<allowlisted-page>&...` emits `telegram_bot_cta_clicked`, then HTTP 302 to the fixed requested bot. No open redirect; no bot message is sent.
- `source`, `utm_source`, `utm_medium`, `utm_campaign`, `utm_term`, `utm_content` are allowlisted, cleaned and capped to 80 characters each.
- Internal page/language/guide links and CTA carry those tags. Browser-back URLs retain them. No cookies, localStorage, cross-session identifier or Telegram identity correlation.
- Arbitrary query values, initData, user ID and referrer are not copied into analytics events. No campaign values enter JSON-LD/canonical/sitemap. Do not put secrets or personal information in campaign labels; standard proxy/Uvicorn access logs can retain requested URLs.
- Aggregate source counts store only date, source bucket and visit count: no cookie, IP, visitor ID, or account ID. Repeated home-page opens count again; these are visits, not unique people, verified bot starts, or conversions.
- Event sink remains `uvicorn.error.public_analytics` at INFO, visible in Railway logs as `public_site_event {JSON}`. The aggregate counter is separate from learner activity and has no public write API.
- Log totals may include refreshes, crawlers and automated requests. Do not interpret them as students or conversion counts. Authenticated end-to-end attribution remains a separate feature.

## I. Validation

See the final validation results below. Tests run against the isolated router without contacting Telegram, payment systems or production DB. The full existing test suite covers course/quiz/homework/access/payment contracts; browser smoke covers only the new public pages.

Reproduce:

```bash
python -m pytest tests/test_public_site.py -q
python -m pytest tests -q
python -m compileall -q app/public_site app/api/public_site.py app/main.py app/config.py scripts/submit_indexnow.py
python -m uvicorn scripts.preview_public_site:app --host 127.0.0.1 --port 8765
# In a second terminal (Playwright + Chromium required):
python -m scripts.check_public_site_browser
```

## J. After deployment — manual checklist

1. Choose the stable public domain before submission. Set `PUBLIC_SITE_URL=https://<public-domain>` in Railway. Keep `/health`, start command, DB and bot configuration unchanged. For a custom domain attach DNS and HTTPS in Railway. No DNS or deployment changes have been made by this task.
2. Deploy reviewed changes, then GET `/`, `/tj/`, `/ru/`, `/uz/`, `/download`, `/desktop-download?lang=uz`, all three TJ guides, `/robots.txt`, `/sitemap.xml` and the OG image. Check rendered source, canonical origin, HTTPS, redirects and mobile CTA. Repeat with Googlebot, Bingbot and OAI-SearchBot user agents; ensure any CDN/WAF permits real crawler IPs. Staging should be protected outside this production crawl configuration.
3. Google Search Console: create a Domain property via the DNS token supplied by Google, or URL-prefix property using `GOOGLE_SITE_VERIFICATION` (meta-token value only) and redeploy. Do not invent a token. Submit `<PUBLIC_SITE_URL>/sitemap.xml`, inspect `/tj/` and guide URLs, and request indexing. Monitor Pages, canonical selection and Search Performance.
4. Bing Webmaster Tools: import the verified Google property or set the issued `BING_SITE_VERIFICATION` meta value and redeploy. Submit the same sitemap and inspect URLs.
5. IndexNow: generate a random ownership key outside Git (e.g. `python -c "import secrets; print(secrets.token_hex(16))"`), save in Railway `INDEXNOW_KEY`, redeploy, check `https://<public-domain>/<key>.txt` returns exactly the key. This is an intentionally public proof-of-ownership key, not a bot/payment credential. Do not put its value into Git or memory files.
6. From a trusted environment with the same config, run `python -m scripts.submit_indexnow` to review public URLs, then `python -m scripts.submit_indexnow --submit` to notify Bing/participating search engines. Tool verifies the key file before POST, uses TLS/timeouts, does not follow redirects, and accepts only HTTP 200/202. No startup hook or automatic network submission exists. Key rotation requires redeploying the key route before submission.
7. Validate schema with Schema.org Validator and inspect Google Rich Results output; absence of a rich-result type is not a schema failure. Check social preview cropping in the actual share services.
8. Monitor Railway `public_site_event` logs, crawler fetch errors and search impressions. These changes enable discovery but do not guarantee ranking, indexing or ChatGPT inclusion. No separate paid “AI indexing” service is required by this implementation.

Official references used:

- [Google localized pages and hreflang](https://developers.google.com/search/docs/specialty/international/localized-versions)
- [Google canonical URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)
- [OpenAI crawler documentation](https://developers.openai.com/api/docs/bots)
- [IndexNow protocol](https://www.indexnow.org/documentation)

## Release feedback draft — not sent

- Release: **HSK AI — шиносоӣ ва роҳнамоҳо ба тоҷикӣ**.
- Announcement: «Саҳифаҳои нави HSK AI омодаанд: шиносоӣ бо курсҳо, роҳнамои оғози забони чинӣ ва истифодаи AI. Саҳифаро кушоед ва гузариш ба ботро санҷед.»
- Changed: public TJ/RU/UZ introductions and three Tajik educational guides; learner course/payment flow is unchanged.
- Test action: «Sinab ko‘rish» → `<PUBLIC_SITE_URL>/tj/`; read the guide, switch language and click the Telegram CTA.
- Target: Tajik-speaking users first; small RU/UZ reviewer segment for their variants.
- Rating: «Саҳифа то чӣ андоза фаҳмо буд? Аз 1 то 5 баҳо диҳед. Чиро беҳтар кунем?»
- Reward text: **Blocked on actual admin choice, not invented.** Before sending, select the real reward/discount supported by the existing Release feedback module and replace `[REWARD]` in «Барои фикру мулоҳизаатон [REWARD] мегиред.»
- After actual grant: «Тавре гуфта будем, [REWARD] ба шумо дода шуд.» Do not use this confirmation unless the reward was successfully granted.
- Metrics: page requests, CTA requests by campaign/language, feedback count, average feedback rating; after indexing, impressions/clicks by query and language. Filter crawler/repeat traffic for acquisition analysis.
- Only send through the existing admin Release feedback module after deployment and explicit admin approval. Nothing has been sent.

## Final validation results (2026-09-20)

- `python -m compileall -q app/public_site app/api/public_site.py app/main.py scripts/check_public_site_browser.py`: passed.
- `python -m unittest tests.test_course_v3_static_data tests.test_download_page_is_readable_without_js`: **40 tests passed**.
- Custom render smoke: passed for public product/article pages, including canonical, meta description, robots, OG/Twitter, JSON-LD, download internal link and no fake ratings/reviews.
- Custom sitemap/robots smoke: passed; sitemap has seven public product/article URLs plus `/download`, and robots allows public/download assets while blocking admin/API/Mini App/private paths.
- Static/runtime download metadata smoke: passed; `/desktop-download` has index/follow metadata and the server path upgrades canonical/social URLs to the configured absolute public origin.
- `git diff --check origin/main..HEAD`: passed.
- `python -m pytest ...`, `tests.test_public_site`, full suite and Chromium browser smoke were not runnable in this scratch runtime because `pytest`, `fastapi`, `httpx`, `playwright`, `sqlalchemy` and `aiogram` are not installed. Run them in the project CI or a dev environment with `requirements-dev.txt`.
- No production bot, production DB, payment, real crawler submission or search-console action was exercised by these checks.

Local screenshot: `/tmp/hsk-seo/mobile.png`. Local preview: `http://127.0.0.1:8765/tj/` while the isolated preview server runs.

### Existing Mini App browser follow-up

After installing Python Playwright, five relevant existing Mini App browser tests were run using the cached Chromium executable (no production services): **4 passed, 1 failed, 66 deselected**.

Passed:
- `test_course_v3_opens_static_map_and_query_lesson_sheet`
- `test_hsk_exam_uses_public_questions_and_server_result`
- `test_subscription_page_smoke`
- `test_subscription_checkout_tracks_one_attempt_through_real_stages`

Existing failure:
- `test_course_v3_support_pages_render_real_static_data`: memorize expects `1/8`, but shows `1/1 — Ma’lumot yuklanmadi`.
- Reproduced the exact failure against a `git archive HEAD` baseline in `/tmp/hsk-seo-head-baseline`, with none of the SEO changes: **1 failed, 70 deselected**. Relevant Mini App static data and test files have no diff against HEAD.
- This is an existing memorize data/fixture-loading issue, not a regression introduced by the SEO router. It was not changed because course logic is outside this task. Follow-up: diagnose memorize standalone fixture/data loading separately.

The committed-to-workspace Python public-page smoke script also passed independently after Playwright installation. Existing homework/result service tests are covered in the full unit/integration suite; no real learner homework or production payment was submitted.

## K. 2026-10-20 information-hub and navigation work (website branch only)

Branch: `codex/website-unified-header-i18n-content-20261020`; not merged into `main`, no production deployment.

- Public product pages (`app/public_site/render.py`) and the existing static installer (`app/static/desktop-download.html`) now use the same four destinations: courses, features, guide and download, plus a globe language dropdown. Shared CSS is `/public-assets/navigation.css`.
- The public site remains server-rendered and crawlable without JavaScript. Hero sections lead with HSK courses and verified product/platform categories instead of a bot launch. Telegram Mini App is a supported access method, not the product's definition.
- `/public-assets/language.js` saves an explicit preference under `hskai.public.language` (no analytics cookie). Public language routes stay at `/tj/`, `/ru/`, `/uz/` and topic equivalents. Download links carry `?lang=tj|ru|uz`; the existing installer script reads the URL first and then the saved preference, retaining its existing platform/referral/release behaviors.
- Nav links retain allowlisted campaign labels. Login tokens, device tokens and other arbitrary query parameters are not propagated.
- `guide/faq` pages expose factual FAQPage JSON-LD alongside existing WebPage/SoftwareApplication metadata. No assertions of search indexing, AI recommendation, test pass, or production deployment are made.
- Smoke and unit test expectations have been extended to cover locale links, product-first hero, the installer header and static language-preference contract. Run the checks in section I and manually test `/download?lang=ru` -> `/ru/guide/` -> `/download?lang=ru`, the other locales, direct entry, first visit, Safari localStorage denial and all four installer platforms before merging.

## iPhone PWA representation (2026-11-09)

The public `/download` page exposes an always-available iOS **WebApplication** with `installUrl` at `https://hskai.app/iphone-pwa`. Do not generate a false iOS `.ipa` or binary `downloadUrl`. The primary iPhone CTA no longer points to Telegram; the bot remains an optional separate channel and referral-specific handoff. The mobile website uses a globe-only language selector and hamburger navigation; the full desktop header is unchanged. See `docs/iphone-pwa/SITE_DOWNLOAD_HANDOFF_2026-11-09.md`.

## 2026-11-09: current download/PWA source-of-truth (PR #291)

The original Telegram-oriented copy and SEO notes earlier in this file document
historical implementation. The **current source change** is that the public
`/download` page exposes iOS as an installable **WebApplication** with
`url` and `installUrl` at `https://hskai.app/iphone-pwa` (no fictitious
native IPA or binary download link). The native Android/macOS/Windows release
listing and canonical URLs remain unchanged.

The iOS primary CTA is PWA. It forwards a validated display language
(`uz`, `ru`, `tj`) and only allowlisted anonymous UTM/source tags;
it never forwards device-link request secrets or attributes ordinary PWA
registration as a Telegram referral. Valid iOS invitations still have a
secondary Telegram-bot verification link until a verified PWA-specific referral
contract exists. This must not inflate native-download or bot-conversion metrics.

At widths at most 850px the public header uses a globe language selector and
hamburger menu; desktop retains inline navigation. Public guide/FAQ copy covers
Safari Share → Add to Home Screen, and official UZ/RU/TJ catalog content is
compiled from `localization/public_site/content.py`.

Status: committed in feature branch; **not a production deployment or Search
Console confirmation**. Verify the tutorial MP4 for an obsolete Railway
hostname, iOS Safari playback, and production `/iphone-pwa` enablement before
promoting the PR.
