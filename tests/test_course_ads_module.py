"""`ads.js` moduli haqiqatan o'rnatiladimi.

Bu testning sababi aniq va u bir marta jonli sodir bo'ldi: `window.CourseAds`
obyekt literali ichida e'lon qilinmagan `_closeLimit` nomi qoldi. JavaScript
literalni baholaganda `ReferenceError` tashladi, ya'ni MODUL UMUMAN
o'rnatilmadi — markazdagi reklama ham, dars yakunidagi reklama ham, limit
paywalli ham jimgina yo'qoldi. Hech qanday xato ko'rinmadi, chunki chaqiruv
joylari `if(!window.CourseAds)return` bilan himoyalangan.

Shuning uchun bu yerda tekshiriladigan narsa mantiq emas: modul eksport
qiladigan HAR BIR nom fayl ichida haqiqatan mavjudmi.
"""

import re
import unittest
from pathlib import Path


ADS = Path("app/static/course_v3_data/ads.js").read_text(encoding="utf-8")


def _exported_names() -> dict[str, str]:
    """`window.CourseAds = {...}` dan `kalit: qiymat` juftlari."""
    # Izohlarda ham "window.CourseAds" uchraydi — haqiqiy tayinlash kerak.
    start = ADS.index("window.CourseAds = {")
    brace = ADS.index("{", start)
    depth, end = 0, brace
    for i in range(brace, len(ADS)):
        if ADS[i] == "{":
            depth += 1
        elif ADS[i] == "}":
            depth -= 1
            if depth == 0:
                end = i
                break
    body = ADS[brace + 1 : end]
    out = {}
    for key, value in re.findall(r"(\w+)\s*:\s*([A-Za-z_$][\w$]*)\s*(?:,|$)", body):
        out[key] = value
    return out


class CourseAdsModuleTests(unittest.TestCase):
    def test_the_module_exports_something(self):
        self.assertTrue(_exported_names(), "eksport ro'yxati topilmadi")

    def test_every_exported_name_is_actually_declared(self):
        """Har bir eksport qilingan nom faylda e'lon qilingan bo'lishi shart.

        Bitta yo'q nom butun modulni o'ldiradi — kalitning o'zi emas,
        LITERAL yiqiladi.
        """
        for key, name in _exported_names().items():
            with self.subTest(export=key, name=name):
                declared = re.search(
                    rf"\b(?:function\s+{re.escape(name)}\s*\(|"
                    rf"(?:var|let|const)\s+{re.escape(name)}\b)",
                    ADS,
                )
                self.assertIsNotNone(
                    declared, f"`{key}` `{name}` ga ishora qiladi, u esa e'lon qilinmagan"
                )

    def test_the_two_placements_are_the_only_ones_offered(self):
        exports = _exported_names()
        self.assertIn("playScreenCenter", exports)
        self.assertIn("playLessonEnd", exports)

    def test_the_limit_paywall_can_be_closed(self):
        # Yopilmaydigan paywall — ekranda qamalib qolish.
        self.assertIn("closeLimit", _exported_names())
        self.assertIn("function _closeLimit(", ADS)


    def test_launch_splash_stays_above_limit_and_ad_overlays(self):
        """New limit sheets must not cover the HSK AI launch animation."""
        course = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        splash = re.search(
            r"#hsk-launch-splash\{[^}]*z-index:(\d+);", course
        )
        limit_overlay = re.search(r"\.caa-ov\{[^}]*z-index:(\d+);", ADS)
        app_ad = re.search(r"\.caa-app\{[^}]*z-index:(\d+);", ADS)
        self.assertIsNotNone(splash)
        self.assertIsNotNone(limit_overlay)
        self.assertIsNotNone(app_ad)
        self.assertGreater(
            int(splash.group(1)),
            max(int(limit_overlay.group(1)), int(app_ad.group(1))),
        )

    def test_limit_sheet_is_not_nested_in_hidden_ad_box(self):
        """The limit backdrop must not hide its own sheet."""
        from html.parser import HTMLParser

        class ParentTracker(HTMLParser):
            def __init__(self):
                super().__init__()
                self.stack = []
                self.parents = None

            def handle_starttag(self, tag, attrs):
                classes = dict(attrs).get("class", "").split()
                if "caa-limit-sheet" in classes:
                    self.parents = list(self.stack)
                if tag not in {"img", "input", "br", "hr", "meta", "link"}:
                    self.stack.append((tag, classes))

            def handle_endtag(self, tag):
                self.assert_tag = tag
                while self.stack and self.stack[-1][0] != tag:
                    self.stack.pop()
                if self.stack:
                    self.stack.pop()

        start = ADS.index("ov.innerHTML = ''")
        end = ADS.index("document.body.appendChild(ov)", start)
        fragments = re.findall(r"'([^']*)'", ADS[start:end])
        self.assertTrue(fragments)
        parser = ParentTracker()
        parser.feed("".join(fragments))
        self.assertIsNotNone(parser.parents)
        self.assertFalse(
            any("caa-box" in classes for _, classes in parser.parents),
            "Limit sheet is inside hidden .caa-box",
        )
        self.assertIn("align-items:center;justify-content:flex-end;overflow:hidden!important", ADS)

    def test_denied_gate_does_not_show_panda_preparing(self):
        course = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        self.assertIn("function renderPracticeGateChecking()", course)
        self.assertIn('el("rc-body").innerHTML=renderPracticeGateChecking();', course)
        self.assertIn('el("pr-stage").innerHTML=renderPracticeGateChecking();', course)
        self.assertEqual(course.count('if(o.status===403){rememberSectionLimit(o.j);showLimit(false);return}'), 2)

    def test_closing_the_paywall_puts_the_overlay_back(self):
        """`limit` klassi qaytarilmasa keyingi reklama paywall bo'lib ochiladi."""
        body = ADS[ADS.index("function _closeLimit("):]
        body = body[: body.index("\n  function ", 1)]
        self.assertIn("closeOverlay()", body)
        self.assertIn('classList.remove("limit")', body)


def _code_only(source: str) -> str:
    """Izoh, matn (string) va regex literallarini bo'shliqqa almashtiradi.

    Nomlarni matndan qidirish uchun bu SHART: `ads.js` ichida butun CSS
    satrlari va uch tilli izohlar bor — ularsiz har qanday skaner
    `rgba(` yoki `bloki (` ni «chaqiruv» deb o'qiydi.
    """
    out = []
    i, n = 0, len(source)
    # Regex literali bo'lishi mumkin bo'lgan joy: `/` dan oldin operator yoki
    # ochiluvchi qavs turgan bo'lsa. Aks holda bu bo'lish amali.
    before_regex = set("(,=:[!&|?{};\n+-*%~^<>")
    while i < n:
        ch = source[i]
        if ch == "/" and i + 1 < n and source[i + 1] == "*":
            end = source.find("*/", i + 2)
            end = n if end < 0 else end + 2
            out.append(" " * (end - i))
            i = end
        elif ch == "/" and i + 1 < n and source[i + 1] == "/":
            end = source.find("\n", i)
            end = n if end < 0 else end
            out.append(" " * (end - i))
            i = end
        elif ch in "\"'":
            j = i + 1
            while j < n and source[j] != ch:
                j += 2 if source[j] == "\\" else 1
            j = min(j + 1, n)
            out.append(" " * (j - i))
            i = j
        elif ch == "/":
            prev = next(
                (c for c in reversed("".join(out)) if not c.isspace()), "\n"
            )
            if prev in before_regex:
                j = i + 1
                in_class = False
                while j < n and (in_class or source[j] != "/"):
                    if source[j] == "\\":
                        j += 1
                    elif source[j] == "[":
                        in_class = True
                    elif source[j] == "]":
                        in_class = False
                    j += 1
                j = min(j + 1, n)
                out.append(" " * (j - i))
                i = j
            else:
                out.append(ch)
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


ADS_CODE = _code_only(ADS)


def _declared_names() -> set[str]:
    """Modul ichida e'lon qilingan HAR QANDAY nom."""
    names = set(re.findall(r"\bfunction\s+([A-Za-z_$][\w$]*)\s*\(", ADS))
    names |= set(re.findall(r"\b(?:var|let|const)\s+([A-Za-z_$][\w$]*)", ADS))
    # `var a=1,b=2` ko'rinishidagi qo'shimcha e'lonlar.
    for chunk in re.findall(r"\b(?:var|let|const)\s+([^;\n]+)", ADS):
        for part in chunk.split(","):
            found = re.match(r"\s*([A-Za-z_$][\w$]*)\s*(?:=|$)", part)
            if found:
                names.add(found.group(1))
    # Funksiya parametrlari va `catch (e)`.
    for params in re.findall(r"\bfunction\s*[A-Za-z_$\w$]*\s*\(([^)]*)\)", ADS):
        for part in params.split(","):
            part = part.strip()
            if re.fullmatch(r"[A-Za-z_$][\w$]*", part):
                names.add(part)
    names |= set(re.findall(r"\bcatch\s*\(\s*([A-Za-z_$][\w$]*)\s*\)", ADS))
    names |= set(re.findall(r"\bfor\s*\(\s*var\s+([A-Za-z_$][\w$]*)", ADS))
    return names


class EveryNameUsedInsideTheModuleExistsTests(unittest.TestCase):
    """Ichkarida chaqiriladigan yordamchilar ham joyida bo'lsin.

    Eksport ro'yxati faqat modul yuklanishida yiqiladi; ichkaridagi yo'q nom
    esa foydalanuvchi tugmani bosgandagina yiqiladi — bu battar.

    Ikkinchi marta aynan shunday bo'ldi: `e.x.onclick=closeAppAd` — bunday
    funksiya yo'q edi (u `closeCenterAd` deb ataladi), qator esa overlay
    ochiladigan joydan OLDIN turardi. Ya'ni markazdagi va dars yakunidagi
    reklama HECH QACHON chiqmagan, xato esa `.catch()` larda yutilgan.

    Shuning uchun bu test endi qo'lda yozilgan ro'yxatga tayanmaydi.
    """

    #: Modul ichida chaqiriladigan va shu faylda e'lon qilinishi SHART
    #: bo'lgan yordamchilar. Ro'yxat pastdagi umumiy skanerga qo'shimcha:
    #: u oqimning umurtqasini nomma-nom qotirib qo'yadi.
    HELPERS = (
        "closeOverlay",
        "resetState",
        "showCenterAd",
        "closeCenterAd",
        "fetchPlacementAd",
        "recordView",
        "_closeLimit",
    )

    #: Brauzer beradigan (yoki tilning o'zi beradigan) va modul e'lon
    #: qilmaydigan nomlar.
    GLOBALS = frozenset(
        {
            "null", "true", "false", "undefined",
            "window", "document", "navigator", "localStorage", "location",
            "setTimeout", "clearTimeout", "setInterval", "clearInterval",
            "Promise", "Object", "Number", "String", "Math", "Date", "JSON",
            "Array", "Error", "isNaN", "parseInt", "parseFloat", "fetch",
            "encodeURIComponent", "decodeURIComponent", "console",
            "requestAnimationFrame", "void", "typeof", "this",
        }
    )

    def test_the_helpers_the_flows_depend_on_are_declared(self):
        for name in self.HELPERS:
            with self.subTest(name=name):
                self.assertRegex(ADS, rf"function\s+{re.escape(name)}\s*\(")

    def test_no_handler_is_wired_to_a_name_that_does_not_exist(self):
        """`x.onclick=nom` — `nom` shu faylda e'lon qilingan bo'lishi shart.

        Aynan shu shakl bir marta butun reklama bo'limini o'ldirgan.
        """
        declared = _declared_names() | self.GLOBALS
        wired = re.findall(
            r"\.on(?:click|change|load|error|ended)\s*=\s*([A-Za-z_$][\w$]*)\s*[;,}]",
            ADS,
        )
        self.assertTrue(wired, "hech qanday handler topilmadi — regex eskirgan")
        for name in sorted(set(wired)):
            with self.subTest(handler=name):
                self.assertIn(
                    name,
                    declared,
                    f"`{name}` handler sifatida ulangan, lekin e'lon qilinmagan",
                )

    def test_every_called_helper_exists(self):
        """`nom(...)` shaklida chaqirilgan har bir nom mavjud bo'lsin."""
        declared = _declared_names() | self.GLOBALS
        # Metod chaqiruvlari (`a.b()`) va kalit so'zlar hisobga olinmaydi.
        called = {
            name
            for name in re.findall(
                r"(?<![.\w$])([A-Za-z_$][\w$]*)\s*\(", ADS_CODE
            )
            if name
            not in {
                "function", "if", "for", "while", "switch", "catch", "return",
                "typeof", "new", "delete", "in", "of", "do", "else",
            }
        }
        missing = sorted(called - declared)
        self.assertEqual(
            missing,
            [],
            f"shu nomlar chaqiriladi, lekin e'lon qilinmagan: {missing}",
        )


class AdFullscreenPlacementContractTests(unittest.TestCase):
    """Darс yakunidagi reklama fullscreen, ekran markazi esa eski modal."""

    ANDROID_SCREEN = Path(
        "android/app/src/main/java/com/pomp/hskai/feature/ad/AdScreen.kt"
    ).read_text(encoding="utf-8")
    ANDROID_VM = Path(
        "android/app/src/main/java/com/pomp/hskai/feature/ad/AdViewModel.kt"
    ).read_text(encoding="utf-8")
    COURSE = Path("app/static/course-v3.html").read_text(encoding="utf-8")

    def test_miniapp_fullscreen_only_for_lesson_end(self):
        self.assertIn('.caa-app.lesson-end{padding:0;', ADS)
        self.assertIn('.caa-app.lesson-end .caa-app-card{width:100%;max-width:none;', ADS)
        self.assertIn('.caa-app.lesson-end .caa-app-media{width:100%;flex:1', ADS)
        self.assertIn('e.ov.classList.toggle("lesson-end",lessonEnd)', ADS)
        self.assertIn('showCenterAd(ad,"screen_center")', ADS)
        self.assertIn('showCenterAd(ad,"lesson_end")', ADS)

    def test_reused_overlay_clears_fullscreen_state(self):
        self.assertIn('appEls.ov.classList.remove("on","lesson-end")', ADS)
        self.assertIn('var lessonEnd=placement==="lesson_end"', ADS)

    def test_close_timer_and_ctas_are_preserved(self):
        self.assertIn('var skip=Math.max(0,Math.min(60,Number(ad&&ad.skip_after_seconds)||0))', ADS)
        self.assertIn('e.cta.textContent=String(ad.button_text||t.appCta)', ADS)
        self.assertIn('e.sub.hidden=!!CFG.paid', ADS)
        self.assertIn('recordView(appState.ad,appState.placement||"screen_center"', ADS)

    def test_limit_sheet_uses_shared_brand_cinnabar(self):
        """Limit-only colors follow HSK AI tokens, not a separate muted palette."""
        android = Path("android/app/src/main/java/com/pomp/hskai/feature/limit/SectionLimitOverlay.kt").read_text(encoding="utf-8")
        tokens = Path("app/static/course_v3_data/design-tokens.css").read_text(encoding="utf-8")
        self.assertIn("--hsk-cinnabar: #E04A40", tokens)
        self.assertIn("--hsk-cinnabar-dark: #B23530", tokens)
        self.assertEqual(ADS.count("var(--hsk-cinnabar,#E04A40)"), 4)
        self.assertIn("var(--hsk-cinnabar-dark,#B23530)", ADS)
        self.assertIn("var(--hsk-on-cinnabar,#160C09)", ADS)
        self.assertIn("import com.pomp.hskai.core.design.ProColors", android)
        self.assertIn("containerColor = ProColors.Cta", android)
        self.assertIn("contentColor = ProColors.OnCta", android)
        palette = Path("android/app/src/main/java/com/pomp/hskai/core/design/ProColors.kt").read_text(encoding="utf-8")
        self.assertIn("val Cta: Color get() = PompColors.Cinnabar", palette)
        self.assertIn("val OnCta: Color get() = PompColors.OnCinnabar", palette)
        self.assertIn("val CtaDeep: Color get() = PompColors.CinnabarInk", palette)
        tokens_android = Path("android/app/src/main/java/com/pomp/hskai/core/design/Color.kt").read_text(encoding="utf-8")
        self.assertIn("val LightCinnabar = Color(0xFFE04A40)", tokens_android)
        self.assertIn("val LightCinnabarInk = Color(0xFFB23530)", tokens_android)
        self.assertIn("val LightOnCinnabar = Color(0xFF160C09)", tokens_android)
        self.assertNotIn("#D2766B", ADS)
        self.assertNotIn("Color(0xFFD2766B)", android)

    def test_cached_ad_module_is_refreshed(self):
        from scripts.i18n_baseline_guard import git_blob_sha1
        digest = git_blob_sha1(Path('app/static/course_v3_data/ads.js').read_bytes())[:12]
        self.assertRegex(self.COURSE, r'/course_v3_data/ads\.js\?v=\d{8}-' + digest)

    def test_android_uses_fullscreen_for_lesson_end_only(self):
        self.assertIn('val placement: String = "screen_center"', self.ANDROID_VM)
        self.assertIn('AdUiState(placement = placement)', self.ANDROID_VM)
        self.assertIn('state.placement == AdViewModel.PLACEMENT_LESSON_END', self.ANDROID_SCREEN)
        self.assertIn('fullScreen = true', self.ANDROID_SCREEN)
        self.assertIn('HskGlassSurface(', self.ANDROID_SCREEN)
        self.assertIn('.weight(1f)', self.ANDROID_SCREEN)
        self.assertIn('.navigationBarsPadding()', self.ANDROID_SCREEN)


class AdAudienceIsTheServersDecisionTests(unittest.TestCase):
    """Reklama kimga chiqishini admin sozlamasi hal qiladi, klient emas.

    Admin panelda joy auditoriyasi ikki xil: "Faqat bepul foydalanuvchilarga"
    va "Hammaga". Ikkinchisi Mini App'da O'LIK boshqaruv edi: dars yakunidagi
    reklama `isPaidUser()` bilan klientda to'silgani uchun admin "Hammaga" ni
    tanlasa ham obunachi hech qachon reklamani ko'rmasdi va admin o'zining
    reklamasini sinab ham ko'ra olmasdi. Android bu tekshiruvni hech qachon
    qilmagan — qaror serverda.
    """

    COURSE = Path("app/static/course-v3.html").read_text(encoding="utf-8")

    def _lesson_end_fn(self) -> str:
        start = self.COURSE.index("function playLessonEndAd(")
        return self.COURSE[start : self.COURSE.index("\n}", start)]

    def test_the_lesson_end_ad_is_not_blocked_for_subscribers_by_the_client(self):
        self.assertNotIn("isPaidUser()||", self._lesson_end_fn())

    def test_the_pending_flag_is_not_blocked_for_subscribers_either(self):
        # `_pendingLessonEndAd` nolga tushsa, reklama chaqiruvga ham yetmaydi.
        line = next(
            row
            for row in self.COURSE.splitlines()
            if "window._pendingLessonEndAd=" in row and "Number(cur" in row
        )
        self.assertNotIn("isPaidUser()", line)

    def test_the_subscribe_card_is_still_hidden_from_subscribers(self):
        # Obunachi reklamani ko'rsa ham, unga "obuna bo'ling" deyilmaydi.
        self.assertIn("paid:isPaidUser()", self._lesson_end_fn())
        self.assertIn("e.sub.hidden=!!CFG.paid", ADS)

    def test_a_deep_link_defers_the_centre_ad_instead_of_dropping_it(self):
        """`resume=1` bilan ochilgan sessiya reklamasiz qolmasin.

        Profildagi tugma Mini App'ni har doim `resume=1` bilan ochadi, ya'ni
        har doim darsga tushadi. Ilgari markazdagi reklama bunday sessiyada
        butunlay tashlab yuborilardi va hech qachon chiqmasdi.
        """
        start = self.COURSE.index("function maybeShowAppOpenAd(")
        body = self.COURSE[start : self.COURSE.index("\n}", start)]
        self.assertIn("CENTER_AD_PENDING=true", body)
        self.assertIn("function flushPendingCenterAd(", self.COURSE)
        # Varaq yopilganda qayta uriniladi.
        close = self.COURSE.index("closeSheet:function()")
        self.assertIn(
            "flushPendingCenterAd();",
            self.COURSE[close : self.COURSE.index("openPaywall:function(", close)],
        )


if __name__ == "__main__":
    unittest.main()
