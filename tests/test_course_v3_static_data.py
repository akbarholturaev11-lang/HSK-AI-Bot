import json
import re
import unittest
from pathlib import Path


BASE = Path("app/static/course_v3_data")
# Har HSK darsi 3-4 so'zlik mini-darslarga (qismlarga) bo'lingan; sonlar —
# flat qismlar soni (parts_manifest.json bilan mos bo'lishi ham tekshiriladi).
EXPECTED_LESSON_COUNTS = {
    "hsk1": 63,
    "hsk2": 72,
    "hsk3": 109,
    "hsk4": 181,
}
EXPECTED_SOURCE_LESSONS = {
    "hsk1": 15,
    "hsk2": 15,
    "hsk3": 20,
    "hsk4": 20,
}


class CourseV3StaticMapTests(unittest.TestCase):
    def test_level_maps_cover_all_lessons_without_demo_progress(self):
        for level, expected_count in EXPECTED_LESSON_COUNTS.items():
            with self.subTest(level=level):
                data = json.loads((BASE / f"{level}.json").read_text(encoding="utf-8"))
                lessons = [
                    lesson
                    for unit in data.get("units", [])
                    for lesson in unit.get("lessons", [])
                ]

                self.assertEqual(data["schema_version"], 2)
                self.assertEqual(data["level"], level)
                self.assertEqual(data["progress"]["xp"], 0)
                self.assertEqual(data["progress"]["completed"], 0)
                self.assertEqual(len(lessons), expected_count)
                # Unit = bitta HSK darsligi darsi; oxirgi tugun — checkpoint.
                self.assertEqual(len(data["units"]), EXPECTED_SOURCE_LESSONS[level])
                for unit in data["units"]:
                    self.assertTrue(unit["lessons"], unit.get("no"))
                    self.assertTrue(unit["lessons"][-1].get("checkpoint"), unit.get("no"))

                manifest = json.loads(
                    (BASE / "parts_manifest.json").read_text(encoding="utf-8")
                )[level]
                self.assertEqual(manifest["total_parts"], expected_count)
                self.assertEqual(
                    [l["n"] for l in lessons], list(range(1, expected_count + 1))
                )

                self.assertEqual(lessons[0]["status"], "current")
                for lesson in lessons[:3]:
                    self.assertFalse(lesson.get("locked_premium", False))
                    self.assertTrue((BASE / level / f"lesson_{lesson['n']:02d}.json").exists())
                for lesson in lessons[3:]:
                    self.assertEqual(lesson["status"], "locked")
                    self.assertTrue(lesson.get("locked_premium", False))
                    self.assertTrue((BASE / level / f"lesson_{lesson['n']:02d}.json").exists())

    def test_course_v3_respects_selected_level_and_real_invite_format(self):
        html = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        onboarding = Path("app/static/course_v3_onboarding.html").read_text(encoding="utf-8")

        self.assertIn("getSelectedLevel()", html)
        self.assertIn("localStorage.getItem(\"hsk_v3_level\")", html)
        self.assertIn('"/api/v3/map?lang="+LANG+"&level="+lv', html)
        # Telegram still requires signed initData. The only alternative is
        # the exact, server-verified iPhone browser route; never a URL preview.
        self.assertIn('if(!INIT_DATA&&!PWA_COURSE_HOST){showAuthGate();finishHskLaunchSplash();return;}', html)
        self.assertIn('PWA_COURSE_HOST=location.pathname==="/iphone-pwa/course"', html)
        self.assertIn('method:"POST",headers:{"X-HSK-PWA-CSRF":actor.csrf}', html)
        self.assertIn('url.replace("/api/v3/map?","/api/v3/pwa/map?")', html)
        self.assertIn("function lessonDataUrl(lv,n)", html)
        self.assertIn('"/api/v3/lesson/content/"+level+"/"+String(Number(n)||0)', html)
        self.assertIn('fetch(lessonDataUrl(lv,n),{headers:Object.assign({"X-Telegram-Init-Data":INIT_DATA},loopHeaders()),cache:"no-store"})', html)
        self.assertNotIn('"/course_v3_data/"+normalizeLevel(lv)+"/lesson_"', html)
        self.assertIn("levelPicker:function", html)
        self.assertIn("/api/v3/invite?lang=", html)
        self.assertNotIn("start=ref_", html)
        self.assertIn("PRONOUNCE_LIMIT_EXCEEDED", html)
        self.assertIn("v3_pronunciation_limit", html)
        # Reklama oqimi butunlay `ads.js` ga ko'chdi: `course-v3.html` da na
        # ikkinchi overlay, na uning endpointlari qolishi kerak. Ikkitasi
        # birga turganda qaysi biri ishlayotganini hech kim ayta olmasdi —
        # aslida esa hech qaysi biri ishlamasdi.
        self.assertNotIn("/api/v3/ad?placement=", html)
        # The single PWA route adapter is transport metadata; ads.js still
        # owns the only overlay and impression request implementation.
        self.assertEqual(html.count('"/api/v3/ad/view"'), 1)
        self.assertIn('"/api/v3/ad/view":"/api/v3/pwa/ad/view"', html)
        self.assertNotIn('fetch("/api/v3/ad/view"', html)
        self.assertNotIn("AdFlow", html)
        ads_js = (BASE / "ads.js").read_text(encoding="utf-8")
        self.assertIn('"/api/v3/ad?placement="', ads_js)
        self.assertIn('"/api/v3/ad/view"', ads_js)
        self.assertIn("/api/v3/lesson/unlock", html)
        self.assertIn("section_completed", html)
        self.assertIn("ratingCountdownText()", html)
        self.assertIn("pendingRankUp", html)
        self.assertIn("loadLatestRating()", html)
        self.assertIn("rank:Number(u.rank||0)", html)
        self.assertIn("referralUsers=[]", html)
        self.assertIn("openRatingUser('+i+',\\'referrals\\')", html)
        self.assertIn("invitePayloadUrl()", html)
        self.assertIn('tg.openTelegramLink(url)', html)
        self.assertIn('d.error==="challenge_cooldown"', html)
        self.assertIn('Math.ceil(Number(seconds||0)/60)', html)
        self.assertNotIn('openTelegramLink("tg://user?id="+u.tgId)', html)
        self.assertNotIn('openWriteTemplates(i,src);', html)
        self.assertIn('ti ti-message-circle', html)
        self.assertNotIn("u.weeklyXp||u.xp||0", html)
        self.assertNotIn("meU.weeklyXp||MAP&&MAP.progress&&MAP.progress.xp", html)
        self.assertIn("awarded_xp", html)
        self.assertNotIn('["+60","XP"]', html)
        self.assertNotIn('["+200","XP"]', html)
        self.assertNotIn('["+50",lu.bonusXp]', html)
        self.assertNotIn("64 / 100", html)
        self.assertNotIn("2'+(LANG", html)
        self.assertIn('event:"checkout_opened"', html)
        self.assertIn("CHECKOUT_NAVIGATING", html)
        self.assertIn('"&sid="+encodeURIComponent(COURSE_SESSION_ID)', html)
        self.assertIn('["course-v3",COURSE_SESSION_ID,event', html)
        self.assertNotIn('sessionStorage.getItem("hsk_v3_session_id")', html)
        subscription = (Path(__file__).parent.parent / "app" / "static" / "subscription.html").read_text(encoding="utf-8")
        self.assertIn('event:"/api/subscription-miniapp/event"', subscription)
        self.assertIn("CHECKOUT_ATTEMPT_ID", subscription)
        self.assertIn("attempt_id:state.attemptId", subscription)
        self.assertIn('trackSubscriptionStage("payment_instructions_viewed")', subscription)
        self.assertIn('trackSubscriptionStage("payment_receipt_selected")', subscription)
        self.assertIn("lockedValueText", subscription)
        self.assertIn("/api/miniapp/onboarding", onboarding)
        self.assertIn("onboarding_started", onboarding)
        self.assertIn('query.set("autostart","1")', onboarding)
        self.assertIn('activation_variant:"direct_start_v1"', onboarding)
        self.assertIn('if(sp.get("autostart")==="1")', html)
        self.assertIn('sp.delete("autostart")', html)
        self.assertIn("hsk_v3_lesson_resume:", html)
        self.assertIn("loadLessonResume(lv,l.n,Flow.queue.length)", html)
        self.assertIn("clearLessonResume((MAP&&MAP.level)||\"hsk1\",cur&&cur.n)", html)
        self.assertIn('lang:LANG,session_id:COURSE_SESSION_ID', html)

    def test_onboarding_default_track_is_server_backed_and_beginner_fallback_is_cache_safe(self):
        onboarding = Path("app/static/course_v3_onboarding.html").read_text(encoding="utf-8")
        course = Path("app/static/course-v3.html").read_text(encoding="utf-8")

        # HSK 3.0 is selected only after server feature discovery. An unavailable
        # track keeps the existing HSK 2.0 beginner/foundation fallback.
        self.assertIn('var step=0,track="hsk30",sel="nhsk1"', onboarding)
        self.assertIn('if(pendingHsk30Draft){track="hsk20";sel="beginner"}', onboarding)
        self.assertIn('fetch("/api/v3/course-tracks"', onboarding)
        # The existing Telegram default can still offer HSK 3.0; on PWA
        # an enabled feature is not an entitlement to the first lesson.
        self.assertIn('var preferHsk30=h30Enabled&&(!PWA_ONBOARDING_HOST||access.allowed===true)', onboarding)
        self.assertIn('track=preferHsk30?"hsk30":"hsk20"', onboarding)
        self.assertIn('sel=preferHsk30?"nhsk1":"beginner"', onboarding)
        # A *verified* disabled HSK 3.0 track retains the HSK 2.0 beginner fallback.
        # A failed fetch must NOT invent feature access or silently change the
        # learner's choice: show the honest retryable loading-error state instead.
        self.assertIn('else if(track==="hsk30"&&!h30Enabled){', onboarding)
        self.assertIn('ONB_TRACK_REMOTE="error"', onboarding)
        self.assertIn('HSK30_STATUS=null;', onboarding)
        self.assertIn('if(step===1)render(false);', onboarding)
        self.assertLess(onboarding.index('{k:"beginner"'), onboarding.index('{k:"hsk1"'))
        self.assertIn('localStorage.removeItem("hsk_v3_start_mode")', onboarding)
        self.assertNotIn('startMode=localStorage.getItem("hsk_v3_start_mode")', onboarding)
        self.assertIn('var query=new URLSearchParams(params.toString())', onboarding)
        self.assertIn('d.user&&d.user.onboarding_completed===false', course)
        self.assertIn('typeof d.user.onboarding_completed!=="boolean"', course)
        self.assertIn('authoritative.completed!==true', course)
        self.assertIn('if(required){', course)
        self.assertIn('if(typeof afterComplete==="function")afterComplete()', course)

    def test_interactive_cards_present_and_level_gated(self):
        """New Duolingo-style cards (sentence_builder, listening_choice,
        dialog_cloze) appear and only use already-learned vocabulary.

        Qismlarga bo'lingandan keyin: har QISM 2-4 yangi so'z o'rgatadi (yoki
        checkpoint — 0 yangi so'z, dialog bilan yakunlaydi); tinglash va dialog
        to'ldirish har HSK darsining qismlar guruhida albatta bor."""
        manifest = json.loads((BASE / "parts_manifest.json").read_text(encoding="utf-8"))
        known_words: set[str] = set()
        known_lines: set[str] = set()
        for level in ("hsk1", "hsk2", "hsk3", "hsk4"):
            for src_lesson in manifest[level]["lessons"]:
                group_types = set()
                for n in src_lesson["parts"]:
                    data = json.loads(
                        (BASE / level / f"lesson_{n:02d}.json").read_text(encoding="utf-8")
                    )
                    where = f"{level}/lesson_{n:02d}"
                    is_checkpoint = n == src_lesson["checkpoint"]
                    self.assertEqual(data["checkpoint"], is_checkpoint, where)
                    self.assertEqual(data["source_lesson"], src_lesson["src"], where)
                    # dialoglar har qismda to'liq ma'lumotnoma sifatida turadi
                    lesson_lines = {
                        ln["zh"]
                        for b in data["dialogues"]
                        for ln in b["dialogue"]
                        if ln.get("zh")
                    }
                    cards = [c for sec in data["sections"] for c in sec["cards"]]
                    new_words = [c["word"]["zh"] for c in cards if c["type"] == "active_word"]
                    if is_checkpoint:
                        self.assertEqual(new_words, [], where)
                    else:
                        self.assertTrue(2 <= len(new_words) <= 4, f"{where}: {len(new_words)} new words")
                    part_words = {w["zh"] for w in data["active_words"]}
                    gate_words = known_words | part_words
                    gate_lines = known_lines | lesson_lines

                    for c in cards:
                        group_types.add(c["type"])
                        if c["type"] == "sentence_builder":
                            ans = c["answer_tokens"]
                            self.assertTrue(2 <= len(ans) <= 8, where)
                            for tok in ans:
                                self.assertIn(tok, c["tokens"], where)
                                self.assertIn(tok, gate_words, f"ungated builder token in {where}")
                            for lang in ("uz", "ru", "tj"):
                                self.assertTrue(c["sentence"].get(lang), where)
                        elif c["type"] == "listening_choice":
                            self.assertEqual(
                                c["options"][c["correct_index"]], c["audio_text"], where
                            )
                            # Listening cards come in two gated flavors: dialogue
                            # LINES or single WORDS (both only already-learned).
                            gate_listen = gate_lines | gate_words
                            for op in c["options"]:
                                self.assertIn(op, gate_listen, f"ungated listen option in {where}")
                        elif c["type"] == "dialog_cloze":
                            blanks = [ln for ln in c["lines"] if ln["blank"]]
                            self.assertEqual(len(blanks), 1, where)
                            self.assertIn(
                                c["options"][c["correct_index"]], gate_lines, where
                            )

                    known_words |= part_words
                    known_lines |= lesson_lines

                # Har HSK darsi (qismlar guruhi) interaktiv bo'lib qoladi:
                # tinglash + dialog to'ldirish.
                where = f"{level}/src_{src_lesson['src']}"
                self.assertIn("listening_choice", group_types, where)
                self.assertIn("dialog_cloze", group_types, where)

    def test_beginner_foundation_has_ten_versioned_mastery_cards(self):
        """Starter 0 is top-level so existing section material refs stay stable."""
        data = json.loads((BASE / "hsk1" / "lesson_01.json").read_text(encoding="utf-8"))
        foundation = data.get("foundation")
        self.assertEqual(foundation["id"], "starter0_hsk1")
        self.assertEqual(foundation["version"], 1)
        self.assertEqual(foundation["required_objectives"], ["meaning", "build", "listen"])
        cards = foundation["cards"]
        self.assertEqual(
            [card["type"] for card in cards],
            ["intro", "choice", "explain", "parts", "builder", "tones",
             "sandhi", "listen_choice", "speak", "result"],
        )
        self.assertEqual(len({card["card_id"] for card in cards}), 10)

        narrate_keys = []
        for card in cards:
            self.assertTrue(card["card_id"])
            narrate_keys.append(card["narrate"])
            for field in ("title", "text", "prompt", "explanation"):
                if field not in card:
                    continue
                for lang in ("uz", "ru", "tj"):
                    self.assertTrue(card[field].get(lang), f"{card['card_id']} {field}/{lang}")
            examples = card.get("examples") or ([card["example"]] if card.get("example") else [])
            self.assertTrue(examples, f"{card['card_id']} Chinese example")
            for example in examples:
                self.assertTrue(example.get("zh"), f"{card['card_id']} zh")
                self.assertTrue(example.get("pinyin"), f"{card['card_id']} pinyin")
                for lang in ("uz", "ru", "tj"):
                    self.assertTrue(
                        example["translation"].get(lang),
                        f"{card['card_id']} translation/{lang}",
                    )

        objectives = {c.get("objective_id") for c in cards if c.get("objective_id")}
        self.assertEqual(objectives, {"meaning", "build", "listen", "speak_bonus"})
        self.assertTrue(next(c for c in cards if c["type"] == "speak")["optional"])
        sandhi = next(c for c in cards if c["type"] == "sandhi")
        self.assertEqual(sandhi["example"]["pinyin"], "nǐ hǎo")
        self.assertEqual(sandhi["natural_pinyin"], "ní hǎo")

        # Foundation kartalari bo'limlarga TUSHMASLIGI shart (ref barqarorligi).
        section_types = {c["type"] for sec in data["sections"] for c in sec["cards"]}
        self.assertFalse(set(card["type"] for card in cards) & section_types - {"builder", "listen_choice"})

        # Faqat HSK1 birinchi qismida; passive `basics` butunlay almashtirilgan.
        for level, count in EXPECTED_LESSON_COUNTS.items():
            for n in range(1, count + 1):
                lesson = json.loads(
                    (BASE / level / f"lesson_{n:02d}.json").read_text(encoding="utf-8")
                )
                self.assertNotIn("basics", lesson, f"{level}/lesson_{n:02d}")
                if level == "hsk1" and n == 1:
                    continue
                self.assertNotIn("foundation", lesson, f"{level}/lesson_{n:02d}")

        # Ovoz matni ekrandagi `narrate` kalitlari bilan bir xil bo'lsin.
        import ast

        tour_src = Path("scripts/gen_tour_audio.py").read_text(encoding="utf-8")
        foundation_display = None
        for node in ast.parse(tour_src).body:
            targets = getattr(node, "targets", [])
            if targets and getattr(targets[0], "id", "") == "FOUNDATION_DISPLAY":
                foundation_display = ast.literal_eval(node.value)
        self.assertIsNotNone(foundation_display, "gen_tour_audio.py FOUNDATION_DISPLAY")
        self.assertEqual(narrate_keys, [f"f{i:02d}" for i in range(1, 11)])
        for lang in ("uz", "ru", "tj"):
            self.assertEqual(set(foundation_display[lang]), set(narrate_keys))
            for key in narrate_keys:
                self.assertTrue(foundation_display[lang][key], f"narration {lang}/{key}")
        # ru AUDIO_TEXT display'dan meros oladi; uz/tj talaffuzga moslangan.
        for key in narrate_keys:
            self.assertGreaterEqual(tour_src.count(f'"{key}":'), 5, f"AUDIO_TEXT {key}")

        # Bundled UZ/RU/TJ narration must be real audio, not empty placeholders.
        import wave

        for lang in ("uz", "ru", "tj"):
            for key in narrate_keys:
                audio = Path("app/static/audio/tour") / lang / f"{key}.wav"
                self.assertTrue(audio.exists(), str(audio))
                with wave.open(str(audio), "rb") as stream:
                    self.assertGreater(stream.getnframes(), 0, str(audio))

    def test_hsk1_first_checkpoint_has_three_versioned_exit_checks(self):
        data = json.loads((BASE / "hsk1" / "lesson_03.json").read_text(encoding="utf-8"))
        ticket = data.get("exit_ticket")
        self.assertEqual(ticket["id"], "hsk1_l1_checkpoint")
        self.assertEqual(ticket["version"], 1)
        self.assertEqual(
            ticket["required_objectives"],
            ["meaning", "listen_dialog", "build_dialog"],
        )
        self.assertEqual([c["type"] for c in ticket["cards"]], ["choice", "listen_choice", "builder"])
        self.assertEqual(
            [c["objective_id"] for c in ticket["cards"]],
            ticket["required_objectives"],
        )
        self.assertEqual(len({c["card_id"] for c in ticket["cards"]}), 3)
        builder = ticket["cards"][-1]
        self.assertEqual(builder["answer_tokens"], ["对不起", "没关系"])
        for card in ticket["cards"]:
            for lang in ("uz", "ru", "tj"):
                self.assertTrue(card["title"][lang], f"{card['card_id']} title/{lang}")
                self.assertTrue(card["prompt"][lang], f"{card['card_id']} prompt/{lang}")
                self.assertTrue(card["explanation"][lang], f"{card['card_id']} explanation/{lang}")
                self.assertTrue(card["example"]["translation"][lang], f"{card['card_id']} tr/{lang}")
            self.assertTrue(card["example"]["zh"])
            self.assertTrue(card["example"]["pinyin"])

        # Exit ticket faqat checkpointda va sections material refsiga kirmaydi.
        for level, count in EXPECTED_LESSON_COUNTS.items():
            for n in range(1, count + 1):
                if level == "hsk1" and n == 3:
                    continue
                lesson = json.loads(
                    (BASE / level / f"lesson_{n:02d}.json").read_text(encoding="utf-8")
                )
                self.assertNotIn("exit_ticket", lesson, f"{level}/lesson_{n:02d}")

    def test_hsk1_first_checkpoint_has_source_backed_sales_outcomes(self):
        checkpoint = json.loads(
            (BASE / "hsk1" / "lesson_03.json").read_text(encoding="utf-8")
        )
        outcome = checkpoint["outcome"]
        next_outcome = checkpoint["next_outcome_preview"]

        self.assertEqual(outcome["id"], "hsk1_l1_first_dialogue")
        self.assertEqual(
            [(row["zh"], row["pinyin"]) for row in outcome["can_do"]],
            [("你好", "nǐ hǎo"), ("对不起", "duìbuqǐ"), ("没关系", "méi guānxi")],
        )
        self.assertEqual(outcome["title"]["tj"], "Гуфтугӯи аввалини чинии шумо омода аст.")
        self.assertEqual(outcome["can_do"][-1]["translation"]["tj"], "Мушкиле нест")

        lesson_four = json.loads(
            (BASE / "hsk1" / "lesson_04.json").read_text(encoding="utf-8")
        )
        real_next_line = next(
            line
            for block in lesson_four["dialogues"]
            for line in block["dialogue"]
            if line["zh"].rstrip("！!。 ") == "谢谢你"
        )
        self.assertEqual(next_outcome["example"], {
            "zh": real_next_line["zh"],
            "pinyin": real_next_line["pinyin"],
            "translation": real_next_line["text"],
        })
        self.assertEqual(next_outcome["title"], lesson_four["subtitle"])

        for localized in [outcome["title"], next_outcome["title"]]:
            self.assertTrue(all(localized.get(lang) for lang in ("uz", "ru", "tj")))
        for example in [*outcome["can_do"], next_outcome["example"]]:
            self.assertTrue(example["zh"])
            self.assertTrue(example["pinyin"])
            self.assertTrue(
                all(example["translation"].get(lang) for lang in ("uz", "ru", "tj"))
            )

        for lesson_no in (1, 2, 4):
            other = json.loads(
                (BASE / "hsk1" / f"lesson_{lesson_no:02d}.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertNotIn("outcome", other)
            self.assertNotIn("next_outcome_preview", other)

    def test_hsk1_first_three_parts_do_not_assess_future_vocabulary(self):
        """Visible examples/options only use material introduced by that point."""
        import re

        known_chars: set[str] = set()
        graded_types = {
            "meaning_guess", "pinyin_choice", "translation_choice", "hanzi_choice",
            "quick_quiz", "sentence_builder", "reverse_builder", "listening_choice",
            "dialog_cloze", "gap_fill", "pronunciation", "match_pairs",
        }

        def han_chars(value) -> set[str]:
            text = json.dumps(value, ensure_ascii=False)
            return set(re.findall(r"[一-鿿]", text))

        for n in (1, 2, 3):
            data = json.loads((BASE / "hsk1" / f"lesson_{n:02d}.json").read_text(encoding="utf-8"))
            where = f"hsk1/lesson_{n:02d}"
            known_chars |= {ch for w in data["active_words"] for ch in w["zh"]}
            # Grammar examples are explicitly taught before their check cards.
            known_chars |= {
                ch
                for grammar in data.get("grammar", [])
                for example in grammar.get("examples", [])
                for ch in example.get("zh", "")
            }
            for block in data.get("dialogues", []):
                for line in block.get("dialogue", []):
                    self.assertFalse(han_chars(line) - known_chars, f"future dialogue example in {where}: {line['zh']}")
            for section in data["sections"]:
                for card in section["cards"]:
                    if card.get("type") not in graded_types:
                        continue
                    self.assertFalse(
                        han_chars(card) - known_chars,
                        f"future assessed content in {where}: {card.get('type')}",
                    )

        checked = "\n".join(
            [
                Path("scripts/seed_hsk1_lesson_01.py").read_text(encoding="utf-8"),
                Path("scripts/gen_course_v3_from_seed.py").read_text(encoding="utf-8"),
            ]
            + [
                (BASE / "hsk1" / f"lesson_{n:02d}.json").read_text(encoding="utf-8")
                for n in (1, 2, 3)
            ]
        )
        self.assertNotIn("nī hǎo", checked)
        self.assertNotIn("可以", checked)
        self.assertIn("nǐ hǎo", checked)
        self.assertIn("ní hǎo", checked)

    def test_edge_swipe_back_shares_one_navigation_path_and_skips_gates(self):
        """Chap chetdan swipe, Telegram BackButton va Android back — uchalasi
        ham bitta `NavBack.goBack()` ni chaqiradi. To'lov, reklama va mukofot
        oynalari gesture bilan aylanib o'tilmasligi shart."""
        html = Path("app/static/course-v3.html").read_text(encoding="utf-8")

        # Uchala kirish nuqtasi ham AYNAN bitta mantiqni chaqiradi.
        self.assertIn("tg.BackButton.onClick(function(){NavBack.goBack()", html)
        self.assertIn('window.addEventListener("popstate",NavBack.onPop)', html)
        self.assertIn("start:function(ev){", html)
        import re as _re

        code = _re.sub(r"/\*.*?\*/", "", html, flags=_re.S)  # izohlar hisobga olinmasin
        self.assertEqual(
            code.count("NavBack.goBack()"), 4,
            "goBack faqat 4 kirish nuqtasidan: BackButton, popstate, swipe va "
            "web Sozlamalar sarlavhasidagi orqaga tugmasi",
        )
        # NXT-019: Settings is a screen on both hosts; Telegram hides this
        # duplicate once its own BackButton owns Back.
        self.assertIn('class="pwa-settings-head"><button type="button" class="hsk-pwa-close hsk-native-back-duplicate" '
                      'onclick="NavBack.goBack()"', code)

        # Access/monetizatsiya gate'lari hech qachon swipe bilan yopilmasin.
        # Ro'yxat SELEKTORLARdan iborat: reklamani `ads.js` chizadi va uning
        # overlaylarida `id` yo'q. Ilgari bu yerda `"adov"` turardi — o'sha
        # overlay olib tashlangach u hech nimani to'smay qolgan bo'lardi.
        block = html.split("BLOCK:[", 1)[1].split("]", 1)[0]
        for gate in ('"#paywall.on"', '"#levelup.on"', '".caa-ov.on"', '".caa-app.on"'):
            self.assertIn(gate, block, f"{gate} BLOCK ro'yxatida bo'lishi shart")
        self.assertIn(
            "document.querySelector(NavBack.BLOCK[i])",
            html,
            "BLOCK selektor bilan tekshirilishi shart, `getElementById` bilan emas",
        )
        self.assertNotIn("adov", html, "eski reklama overlayi butunlay olib tashlangan")
        layers = html.split("LAYERS:[", 1)[1].split("\n  ],", 1)[0]
        for gate in ("paywall", "adov", "levelup"):
            self.assertNotIn(f'id:"{gate}"', layers, f"{gate} yopiladigan qatlam BO'LMASIN")

        # Qatlamlar mavjud yopish funksiyalarini ishlatadi (yangi mantiq yo'q).
        for existing in ("App.tourEnd()", "App.closeSheet()", "closeUserProfile()",
                         "App.closeWriter()", "App.requestExitFlow()"):
            self.assertIn(existing, layers, existing)

        # Chet zonasi va threshold talab qilingan oraliqda.
        edge = int(html.split("EDGE:", 1)[1].split(",", 1)[0])
        min_px = int(html.split("MIN:", 1)[1].split(",", 1)[0])
        self.assertTrue(8 <= edge <= 32, f"edge zone {edge}px")
        self.assertTrue(70 <= min_px <= 100, f"threshold {min_px}px talab: 70-100")

        # touchmove passiv BO'LMASLIGI kerak — aks holda Telegram'ning o'z
        # gorizontal gesture'ini bostirib bo'lmaydi.
        self.assertIn('"touchmove",NavBack.move,{passive:false}', html)
        # touchstart ham passiv emas: brauzer PWA'da chap chetdagi tegish
        # tizimning o'z history-swipe'ini to'xtatish uchun egallanadi, aks holda
        # bitta svayp 2 bo'lim orqaga qaytaradi (qarang SYS_EDGE).
        self.assertIn('"touchstart",NavBack.start,{passive:false}', html)
        self.assertIn("PWA_COURSE_HOST&&t.clientX<=NavBack.SYS_EDGE&&ev.cancelable", html)

        # Lesson exit is explicit and confirmed; forced access exits remain separate.
        self.assertIn('onclick="App.requestExitFlow()"', html)
        self.assertIn('onclick="App.confirmExitFlow()"', html)
        self.assertIn('onclick="closeUserProfile()"', html)

    def test_pwa_navigation_keeps_screen_history_and_enables_dictionary_back_controls(self):
        """Back returns to the previous screen on both hosts (NXT-019); gestures keep their host rules."""
        course = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        dictionary = Path("app/static/hsk-lugat.html").read_text(encoding="utf-8")
        self.assertIn('if(previous!==s&&!NAVBACK_SCREEN_CHANGE){', course)
        self.assertIn('var destination=SCREEN_HISTORY.pop()||"course";', course)
        self.assertIn('if(!PWA_COURSE_HOST&&t.clientX>NavBack.EDGE)return', course)
        self.assertIn('PWA_COURSE_HOST?Math.min(56,Math.max(32,width-t.clientX-8)):NavBack.MIN', course)
        self.assertIn('dx<12||dx<Math.abs(dy)*1.25', course)
        self.assertIn('hsk-pwa-embedded', dictionary)
        self.assertIn('html.hsk-embedded:not(.hsk-pwa-embedded) .hsk-native-back-duplicate', dictionary)
        self.assertIn('html.hsk-pwa-embedded .hsk-native-back-duplicate{display:flex!important}', dictionary)
        self.assertIn('window.parent.RESOURCE.close();return;', dictionary)

    def test_free_parts_end_on_a_whole_hsk_lesson_for_hsk1_and_hsk2(self):
        """Bepul chegara yarim darsda emas, to'liq HSK darsligi darsi oxirida.

        hsk1/hsk2 manifestdan hisoblanadi (1-darsning oxirgi qismi), hsk3/hsk4
        ataylab eski 2 qismlik ko'rinishda qoladi — u yerda 1-dars 6-9 qismdan
        iborat va to'liq ochish bepul kontentni bir necha barobar oshirardi.
        """
        import ast

        src = Path("app/services/course_miniapp_access_service.py").read_text(encoding="utf-8")
        table = None
        for node in ast.parse(src).body:
            targets = getattr(node, "targets", [])
            if targets and getattr(targets[0], "id", "") == "FREE_COURSE_PARTS_BY_LEVEL":
                table = ast.literal_eval(node.value)
        self.assertIsNotNone(table, "FREE_COURSE_PARTS_BY_LEVEL")

        # None = manifestdan olinadi.
        for level in ("beginner", "hsk1", "hsk2"):
            self.assertIsNone(table[level], f"{level} manifestga bog'lanishi kerak")
        for level in ("hsk3", "hsk4", "hsk4a", "hsk4b"):
            self.assertEqual(table[level], 2, f"{level} o'zgarmasligi kerak")

        manifest = json.loads((BASE / "parts_manifest.json").read_text(encoding="utf-8"))
        for level in ("hsk1", "hsk2"):
            first = manifest[level]["lessons"][0]
            # Chegara aynan 1-darsning checkpoint qismi bo'lsin: user darsni
            # to'liq tugatadi, keyin limitga uriladi.
            self.assertEqual(
                max(first["parts"]), first["checkpoint"],
                f"{level}: 1-dars oxirgi qismi checkpoint bo'lishi kerak",
            )

    def test_segment_discount_campaign_can_notify_users(self):
        """Admin Mini App'da yaratilgan SEGMENT chegirmasi haqida ham userlar
        xabar oladi.

        `list_due_notifications` `notify_enabled IS TRUE` bo'yicha filtrlaydi.
        Ilgari Mini App yo'lida bu maydon segment kampaniyasi uchun qat'iy
        `False` edi — chegirma yaratilardi, lekin hech kimga xabar bormasdi.
        """
        main_src = Path("app/main.py").read_text(encoding="utf-8")
        self.assertNotIn(
            'notify_enabled=bool(payload.get("notify_enabled")) if target_id else False',
            main_src,
            "segment kampaniyasida xabar qayta o'chirib qo'yilgan",
        )
        self.assertIn('notify_enabled=bool(payload.get("notify_enabled"))', main_src)

        # Formada ham segment uchun tanlov bo'lsin, aks holda backend hech
        # qachon True qiymat olmaydi.
        admin_src = Path("app/static/admin.html").read_text(encoding="utf-8")
        self.assertIn('id="cmNotifySegment"', admin_src)
        self.assertIn('p.notify_enabled=$("cmNotifySegment")', admin_src)

        # Xabar 3 tilda quriladi (til bo'yicha maydon + fallback).
        notify_src = Path("app/services/discount_notification_service.py").read_text(encoding="utf-8")
        self.assertIn('getattr(campaign, f"title_{lang}", None)', notify_src)
        self.assertIn('getattr(campaign, f"reason_{lang}", None)', notify_src)

    def test_hsk_exam_uses_server_material_and_server_grading(self):
        html = Path("app/static/course_v3_test.html").read_text(encoding="utf-8")
        ads = Path("app/static/course_v3_data/ads.js").read_text(encoding="utf-8")

        self.assertIn('testPost("/api/v3/exams/start"', html)
        self.assertIn('testPost("/api/v3/exams/complete"', html)
        self.assertIn('"/api/v3/exams/start":"/api/v3/pwa/exams/start"', html)
        self.assertIn('"/api/v3/exams/complete":"/api/v3/pwa/exams/complete"', html)
        self.assertIn('"X-HSK-PWA-CSRF":s.csrf', html)
        self.assertIn("selected_index:k", html)
        self.assertNotIn('fetch("/course_v3_data/exams/"', html)
        self.assertIn('if(!o.ok||!o.j||!o.j.ok){showEmpty();return}', html)
        self.assertIn("document.documentElement.lang=LANG", html)
        self.assertIn('back:"Kursga qaytish"', html)
        self.assertNotIn('localStorage.setItem("hsk_v3_level",level)', html)

        mistakes = Path("app/static/course_v3_mistakes.html").read_text(encoding="utf-8")
        self.assertIn('category="+encodeURIComponent(ACTIVE_CAT)', mistakes)
        self.assertIn("MISTAKE_PAGE.has_more", mistakes)
        self.assertIn("q.audio_text", mistakes)
        self.assertIn("access_ref:accessRef", html)
        # Reklama hech narsani ochmaydi, shuning uchun bayroq o'zgaruvchi
        # emas: klient uni har doim `false` yuboradi.
        self.assertIn("ad_supported:false", html)
        # Reklama ko'rib bo'limni ochish OLIB TASHLANDI — chaqiruv ham yo'q.
        self.assertNotIn('CourseAds.play(', html)
        for duration in (25, 30, 35, 40):
            self.assertIn(f"min:{duration}", html)
        self.assertIn("EXD.duration_min", html)
        # `access_ref` reklama bilan kirish ochish uchun edi — u olib
        # tashlandi, shuning uchun endi bo'lmasligi KERAK.
        self.assertNotIn("access_ref:accessRef", ads)
        # Urinish tokeni tarmog'i ham reklama-bilan-ochish uchun edi —
        # u ham to'liq olib tashlandi.
        self.assertNotIn('/api/v3/ad/attempt', ads)
        # Izohda so'z sifatida qolishi mumkin; kodda YUBORILMASLIGI kerak.
        self.assertNotIn("attempt_token:", ads)
        # Ko'rilgani baribir serverga yoziladi: kunlik chegara shu qatorlardan
        # sanaladi, klientning localStorage hisoblagichidan emas.
        self.assertIn('fetch("/api/v3/ad/view"', ads)

    def test_mistake_ad_review_uses_bound_retry_safe_authorization(self):
        html = Path("app/static/course_v3_mistakes.html").read_text(encoding="utf-8")

        self.assertIn('feature:"mistake_review"', html)
        # Reklama ko'rib xatolar bo'limini ochish OLIB TASHLANDI.
        self.assertNotIn('CourseAds.play(', html)
        self.assertIn("access_ref:accessRef", html)
        self.assertIn("clearReviewAccessRef()", html)
        self.assertIn('mistakesPost("/api/miniapp/mistakes/review/answer"', html)
        self.assertIn('"/api/miniapp/mistakes/review/answer":"/api/v3/pwa/mistakes/review/answer"', html)
        self.assertIn('"X-HSK-PWA-CSRF":s.csrf', html)
        self.assertNotIn("q.answer_index", html)
        self.assertNotIn("q.explanation", html)
        self.assertNotIn('.catch(function(){startReview(true)', html)

    def test_course_v3_captures_lesson_mistakes_and_keeps_challenge_answer_key_private(self):
        html = Path("app/static/course-v3.html").read_text(encoding="utf-8")

        self.assertIn("function rememberLessonMistake", html)
        self.assertIn("mistakes:(Flow.mistakes||[]).slice(0,50)", html)
        self.assertIn("correct_index:null", html)
        self.assertIn("Javob qabul qilindi", html)
        self.assertIn("Natija raund oxirida serverda tekshiriladi", html)
        self.assertIn("Результат проверит сервер в конце раунда", html)
        self.assertIn("Натиҷаро сервер дар охири раунд месанҷад", html)
        self.assertIn("Array.isArray(d.wrong_items)", html)
        self.assertIn("d.wrong_items:[]).slice(0,4)", html)
        self.assertIn("Xatolarni takrorlang", html)
        self.assertNotIn("var ans=Number(q.answer_index||0)", html)

    def test_lesson_end_ad_runs_after_celebration_and_the_server_picks_who_sees_it(self):
        html = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        ads = Path("app/static/course_v3_data/ads.js").read_text(encoding="utf-8")

        # Reklama moduli darslar sahifasiga ham ulangan.
        self.assertIn("/course_v3_data/ads.js", html)
        # Dars tugagach belgilanadi. Obunachi tekshiruvi klientda EMAS: joy
        # auditoriyasini admin sozlaydi ("faqat bepul" yoki "hammaga") va
        # serverning o'zi kerak bo'lsa bo'sh javob qaytaradi.
        self.assertIn("window._pendingLessonEndAd=(INIT_DATA||PWA_COURSE_HOST)?", html)
        self.assertIn("paid:isPaidUser()", html)
        # Bayram/streak/reyting ekranlaridan KEYIN — closeLevelUp ichida.
        self.assertIn("if(playLessonEndAd(go))return;", html)
        self.assertIn('App.goPay("v3_lesson_end_ad")', html)
        # Reklama bo'lmasa yoki yiqilsa — jim o'tib xaritaga qaytadi.
        self.assertIn("CourseAds.playLessonEnd(lessonN)", html)
        # Modul joyni serverga uzatadi va dars yakunida obuna kartasi chiqadi.
        self.assertIn('fetchPlacementAd("lesson_end")', ads)
        self.assertIn('function isLessonEnd(){return CFG.slot==="lesson_end"}', ads)
        # Obuna asosiy CTA bo'lib qoladi; admin tashqi link bersa, uning alohida
        # knopkasi ham yakuniy blokda ko'rinadi.
        self.assertIn("function renderLessonEndExternal(ad)", ads)
        # Tashqi CTA modalning o'z tugmasi orqali chiqadi.
        self.assertIn("e.cta.onclick=function(){ openAppLink(ad.link_url); };", ads)
        # Dars yakunida obuna taklifi ham bo'ladi — joyning butun ma'nosi shu.
        self.assertIn('var lessonEnd=placement==="lesson_end"', ads)
        self.assertIn("if(lessonEnd){", ads)
        self.assertIn("e.sub.hidden=!!CFG.paid", ads)
        self.assertIn("CFG.onSubscribe()", ads)
        self.assertIn('class="caa-cta ghost caa-ext"', ads)
        self.assertIn("ad.button_text", ads)
        for key in ("leLabel:", "leNote:", "leSubTitle:", "leExternal:"):
            self.assertEqual(ads.count(key), 3, f"{key} 3 tilda bo'lishi kerak")

    def test_limit_offer_keeps_reason_box_and_lesson_ad_context(self):
        html = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        ads = Path("app/static/course_v3_data/ads.js").read_text(encoding="utf-8")

        self.assertIn(".caa-ov.limit .caa-sub-t{display:none!important}", ads)
        self.assertIn(".caa-ov.limit .caa-sub-desc{display:none!important}", ads)
        limit_body = ads[ads.index("function showLimitPromo(opts)"):
                         ads.index("App reklamasi", ads.index("function showLimitPromo(opts)"))]
        self.assertIn("els.limitWhy.textContent=opts.reason||LIMIT_REASONS[lang][feature]", limit_body)
        self.assertIn('els.ov.classList.add("on","limit")', limit_body)
        self.assertNotIn("els.subTitle.textContent=t.limitHead", ads)
        self.assertNotIn("els.subDesc.textContent=t.limitSub", ads)

        # Dars-reklama darvozasi OLIB TASHLANDI. U `lessonNeedsAd()` ortida
        # turardi, u esa doim `false` qaytarardi — ya'ni butun tarmoq, va u
        # bilan birga trial taklifi ham, hech qachon ekranga chiqmasdi.
        self.assertNotIn("function lessonAdWhyText(l)", html)
        self.assertNotIn("function startLessonAdGate(", html)
        self.assertNotIn("v3_lesson_ad_offer", html)
        # NXT-019 (package 3): every course limit opens the shared inline Pro
        # sheet on both hosts; the course no longer calls the ads.js window.
        # The free Pro at a limit is the server's decision (pro_offer.py): its
        # sheet opens only with an `offer`, otherwise this Pro sheet as before.
        self.assertNotIn("CourseAds.showLimitPromo(", html)
        self.assertIn("function openLimitPro(source,onLeave,onPaid){", html)
        self.assertIn('if(ctx!=="pronLimit"&&window.HskProOffer&&HskProOffer.open(ctx)||openLimitPro(source))return;', html)
        self.assertIn("var cb=opts.onSubscribe||CFG.onSubscribe", limit_body)
        self.assertNotIn("trialStart(", limit_body)
        self.assertNotIn("opts.onTrial", limit_body)

    def test_practice_limit_status_is_loaded_on_demand_without_spending_the_gate(self):
        html = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        ads = Path("app/static/course_v3_data/ads.js").read_text(encoding="utf-8")

        # Startup'da barcha practice limitlarini ketma-ket so'rash ortiqcha
        # server yuk edi. Holat faqat haqiqiy gate ochilganda olinadi.
        self.assertNotIn("function prefetchPracticeLimitStatus()", html)
        self.assertNotIn("PRACTICE_STATUS_PREFETCHED", html)
        self.assertIn('"/api/v3/limits/status"', html)
        status_body = html[
            html.index("function practiceLimitStatus(") : html.index(
                "window.CourseLimitStatus="
            )
        ]
        self.assertNotIn('"/api/v3/practice/daily-gate"', status_body)
        self.assertIn("PRACTICE_LIMIT_STATUS_VERSIONS", html)
        self.assertIn("window.CourseLimitStatus={get:practiceLimitStatus", html)
        limit_body = ads[ads.index("function showLimitPromo(opts)"):
                         ads.index("App reklamasi", ads.index("function showLimitPromo(opts)"))]
        self.assertIn("if(!opts.reason&&CFG.initData){", limit_body)
        self.assertIn('fetch("/api/v3/limits/status",{', limit_body)
        self.assertIn('body:JSON.stringify({feature:currentFeature})', limit_body)
        self.assertIn('els.limitWhy.textContent=d.limit_text', limit_body)
        self.assertNotIn('"/api/v3/practice/daily-gate"', limit_body)

    def test_lesson_flow_reserves_limit_at_start_and_keeps_retry_path(self):
        html = Path("app/static/course-v3.html").read_text(encoding="utf-8")

        self.assertIn("function reserveLessonStart(l)", html)
        self.assertIn('"/api/v3/lesson/start"', html)
        start_body = html[
            html.index("function startLesson(") : html.index("function lessonMaterialRef(")
        ]
        self.assertIn(
            "reserveLessonStart(l).then(function(){return loadLessonData", start_body
        )

        # Limit/admin qarori server mapidan keladi. Klient eski hardcoded
        # free-part formulasi bilan keyingi darsni o'zi ochmasligi kerak.
        self.assertNotIn("function freeCoursePartsForLevel(", html)
        apply_body = html[
            html.index("function applyLessonDone(") : html.index("function flowDone()")
        ]
        self.assertNotIn('next.status="current"', apply_body)
        self.assertIn("applyLocalProgress(d.completed_lessons_count)", apply_body)
        # Progress selects the current marker; the existing shared gate still
        # decides whether that lesson can actually start.
        local_progress = html[html.index("function applyLocalProgress("):
                              html.index("function unlockSkipLesson(")]
        self.assertIn('else if(l.n===completed+1){l.status="current"', local_progress)
        self.assertIn('else{l.status="locked"', local_progress)
        self.assertIn('if(isPremiumLocked(l)){openLockedLessonSheet(idx);return}', start_body)

        # Complete/save xatosida oxirgi karta recoverable bo'ladi — aks holda
        # CTA yashirin qolib, userga "qotib qoldi" bo'lib ko'rinadi.
        self.assertIn("function showLessonCompleteRetry(msg)", html)
        self.assertIn("showLessonCompleteRetry(serverSaveErrorText", html)
        self.assertIn("cta.onclick=function(){setLessonFlowControls();flowDone()}", html)
        self.assertIn("position:sticky;bottom:0", html)
        self.assertIn('scrollIntoView({block:"end"})', html)
        self.assertIn("function showGateLoading()", html)
        self.assertIn("showGateLoading();", html)

    def test_admin_can_attach_external_cta_to_lesson_end_ad(self):
        html = Path("app/static/admin.html").read_text(encoding="utf-8")

        # Tur "dars yakuni" deb ATALMAYDI: joy ham shunday nomlanadi va
        # ikkalasi bir panelda yonma-yon turardi. Tur reklamaning
        # ko'rinishini belgilaydi (obuna tugmasi bilanmi), joyni esa
        # alohida maydon belgilaydi.
        self.assertIn('value="dars_yakuni">👑 Обуна таклифи билан', html)
        # Qaysi turga qaysi maydon kerakligi endi bitta jadvalda turadi va
        # ro'yxatda yo'q maydon formadan butunlay yo'qoladi. Ilgari u
        # o'chirilgan holda ko'rinib turardi — admin uni ko'rar, lekin nega
        # to'ldira olmasligini tushunmasdi.
        self.assertIn("const CA_TYPE_SPEC={", html)
        self.assertIn('buttonLabel:"Ташқи ҳавола тугмаси"', html)
        self.assertIn('linkLabel:"Ташқи ҳавола (ихтиёрий)"', html)
        self.assertIn("el.hidden=on.indexOf(el.dataset.caField)<0", html)
        # Yashiringan maydon yuborilmaydi ham: ko'rinmaydigan katak jimgina
        # saqlanib ketmasin.
        self.assertIn('caFields.indexOf("button")<0?""', html)

    def test_desktop_installer_flow_is_direct_and_available_on_all_ad_surfaces(self):
        course = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        download = (BASE / "desktop-download.js").read_text(encoding="utf-8")
        download_css = (BASE / "desktop-download.css").read_text(encoding="utf-8")
        ads = (BASE / "ads.js").read_text(encoding="utf-8")
        landing = Path("app/static/desktop-download.html").read_text(encoding="utf-8")
        landing_js = Path("app/static/desktop-download-page.js").read_text(
            encoding="utf-8"
        )

        self.assertNotIn("app.downloadFile(", download)
        self.assertIn('app.openLink(url)', download)
        self.assertIn("data.download_page_url || data.download_url", download)
        self.assertIn('"/api/v3/desktop-download/started"', download)
        self.assertIn('transport: transport', download)
        self.assertNotIn('showConfirm(text().mobileWarning', download)
        self.assertIn('button.dataset.pddDestinationAction = destination', download)
        self.assertIn('"share"', download)
        self.assertIn('"copy"', download)
        self.assertIn('"desktop_download_entry_seen"', download)
        self.assertIn('"desktop_download_chooser_opened"', download)
        self.assertIn('"desktop_download_destination_selected"', download)
        self.assertIn("cleanTransferUrl", download)
        self.assertNotIn("message_sent", download)
        self.assertNotIn("close_mini_app", download)
        # The desktop installers still never close the Mini App: the file is
        # downloaded in a browser and the learner stays where they were. The
        # single close belongs to Android, whose file lands in the chat this
        # Mini App is sitting on top of.
        self.assertEqual(download.count("app.close()"), 1)
        self.assertEqual(download.count("closeMiniApp();"), 1)
        self.assertIn("function closeMiniApp()", download)
        self.assertIn("sendAndroidToChat(source);", download)
        self.assertIn('event: "android_apk_to_chat"', download)
        # Nothing is opened for Android any more, so the transfer URL that fed
        # that link is gone along with the requirement for one.
        self.assertNotIn("transferUrls.android", download)
        self.assertIn("return Boolean(state.platforms.android);", download)

        self.assertIn('id="pomp-desktop-profile-root"', course)
        # `#ad-desktop` eski `#adov` overlayining ichida edi va u overlay
        # bilan birga ketdi. Reklama ichidagi ilova bloki endi FAQAT
        # `mountAdPromoTrigger` orqali chiziladi, ya'ni bitta yo'l qoldi.
        self.assertNotIn('id="ad-desktop"', course)
        self.assertNotIn("ad-desktop", download)
        self.assertNotIn("syncAdPromo", download)
        self.assertIn('queuePromo("lesson_end_promo"', course)
        # Desktop promosi endi dars yakunidagi modalda.
        self.assertIn("mountAdPromoTrigger", ads)
        self.assertIn('<div class="caa-desktop" hidden></div>', ads)
        # Joy shart bilan hisoblanmaydi: blok `if(isLessonEnd())` ning
        # ichida, ya'ni `screen_center_ad` ga tushadigan tarmoq hech qachon
        # ishlamasdi va olib tashlandi.
        self.assertIn(
            'mountAdPromoTrigger(e.promo,{placement:"lesson_end_ad"})', ads
        )
        self.assertNotIn("screen_center_ad\"", ads)
        self.assertNotIn('<button class="caa-desktop"', ads)
        self.assertLess(ads.index('caa-pay"></button>'), ads.index('caa-cont"></button>'))
        self.assertLess(
            ads.index('caa-cont"></button>'),
            ads.index('<div class="caa-desktop" hidden></div>'),
        )
        self.assertIn('var block = element("section", "pdd-ad-download")', download)
        self.assertIn("function shouldShowAdPromoEntry()", download)
        self.assertIn('state.promoReason === "already_installed"', download)
        self.assertIn('actions.classList.add("pdd-ad-download-actions")', download)
        # Android qo'shildi; iOS'ning maqsadi native ilova emas, iPhone PWA
        # (bir martalik kirish havolasi orqali).
        self.assertIn(
            'var APP_PROMO_PLATFORMS = ["macos", "windows", "android", "ios"]', download
        )
        self.assertIn("buildOsButton(platform, source)", download)
        self.assertNotIn('buildOsButton("android", source)', download)
        self.assertNotIn('buildOsButton("ios", source)', download)
        self.assertIn("homePromptDailyLimitReached", download)
        self.assertIn("incrementHomePromptDailyCount", download)
        self.assertIn("platform_targets", download)
        self.assertIn("safePromoMediaUrl", download)
        self.assertIn("buildPromoMedia", download)
        self.assertIn("pdd-ad-download-media", download)
        self.assertNotIn('element("button", "pdd-ad-trigger")', download)
        self.assertIn('prepareTransfer(destination, platform, data.transfer_url)', download)
        self.assertLess(
            download.index("fetch(REQUEST_ENDPOINT, requestOptions)"),
            download.index("prepareTransfer(destination, platform, data.transfer_url)"),
        )
        self.assertIn('z-index: 9101', download_css)
        self.assertIn('z-index: 9102', download_css)
        self.assertIn("z-index:9000", ads)
        self.assertIn('href="/desktop-download-page.css', landing)
        self.assertIn('src="/desktop-download-page.js', landing)
        self.assertIn('src="/assets/hsk-ai-logo-256.png"', landing)
        self.assertIn('<link rel="canonical" href="/download">', landing)
        self.assertIn('<meta name="robots" content="index,follow">', landing)
        self.assertIn('Скачать HSK AI — Android, macOS, Windows и PWA для iPhone', landing)
        self.assertIn('Safari', landing)
        self.assertIn('image.src = "/assets/hsk-ai-logo-256.png"', download)
        self.assertIn('var source = "/assets/hsk-ai-devices.jpg"', download)
        self.assertIn('image.addEventListener("error", function ()', download)
        self.assertIn('logo.src = "/assets/hsk-ai-avatar.webp"', download)
        # Profil kartasi qurilmalar rasmini ko'rsatadi; mahsulot ko'rinishi
        # faqat promo oynasida qoldi.
        self.assertIn("buildProfileDeviceVisual()", download)
        self.assertIn('buildProductPreview("modal")', download)
        self.assertNotIn('element("span", "pdd-seal", "桌")', download)
        self.assertNotIn('element("span", "pdd-laptop-seal", "桌")', download)
        self.assertNotIn("<script>", landing)
        # The page asks one endpoint for every platform now, not the desktop
        # pair alone: iOS, macOS, Android and Windows are all offered on it.
        self.assertIn('"/api/v3/apps/public-status"', landing_js)
        self.assertIn('url.searchParams.set("request", token)', landing_js)

        # `course-v3.html` ham shu ro'yxatda: versiyasi qolgan sahifalardan
        # orqada qolsa, aynan asosiy ekranda eski skript keshda qolardi.
        for page in (
            "course-v3.html",
            "course_v3_memorize.html",
            "course_v3_mistakes.html",
            "course_v3_pronunciation.html",
            "course_v3_recognition.html",
            "course_v3_test.html",
        ):
            html = Path("app/static", page).read_text(encoding="utf-8")
            self.assertIn(
                "/course_v3_data/desktop-download.css?v=20261110-d3164c95f1bd", html, page
            )
            # Ikkala skript `immutable`, bir yillik cache bilan beriladi
            # (`app/main.py`, STATIC_ASSET_HEADERS), ya'ni faylni o'zgartirish
            # YETARLI EMAS — `?v=` ko'tarilmasa eski nusxa brauzerda qoladi.
            self.assertIn(
                "/course_v3_data/desktop-download.js?v=", html, page
            )
            from scripts.i18n_baseline_guard import git_blob_sha1
            digest = git_blob_sha1(Path('app/static/course_v3_data/ads.js').read_bytes())[:12]
            self.assertRegex(html, r'/course_v3_data/ads\.js\?v=\d{8}-' + digest)

    def test_profile_carousel_replaces_full_height_app_card_and_keeps_deep_link(self):
        course = Path("app/static/course-v3.html").read_text(encoding="utf-8")
        download = (BASE / "desktop-download.js").read_text(encoding="utf-8")
        carousel = (BASE / "profile-carousel.js").read_text(encoding="utf-8")
        css = (BASE / "profile-carousel.css").read_text(encoding="utf-8")
        main = Path("app/main.py").read_text(encoding="utf-8")

        # One compact slot (owner, 2026-12-07): under the name for non-paid users, starting on the Pro
        # card before the first carousel mount; after Friends for paid users.
        self.assertIn('id="hsk-profile-promo-root"', course)
        self.assertNotIn("+proProfileCard()", course)
        render = course[course.index("function renderProfile()"):course.index("function salesValueCopy()")]
        self.assertIn("var promoFirst=!paid,promo='<div id=\"hsk-profile-promo-root\">'", render)
        loop = render.index("+loopWordsHtml()")
        streak = render.index("p.calTitle", loop)
        self.assertLess(render.index('+(promoFirst?promo:"")'), loop)
        self.assertLess(loop, streak)
        self.assertLess(streak, render.index("+friendsLink"))
        self.assertLess(render.index("+friendsLink"), render.index('+(promoFirst?"":promo)'))
        self.assertIn('HskProfileCarousel.select("pro")}window.HskProfileCarousel.mount()', render)
        self.assertIn("if(track&&track.isConnected&&track.clientWidth)advance(n);else current=n", carousel)
        self.assertIn('id="pomp-desktop-profile-root"', course)
        self.assertIn('params.get("desktop_download") === "1"', download)
        self.assertIn('HskProfileCarousel.select("apps")', download)
        self.assertNotIn('host.appendChild(card)', download)
        self.assertIn("function openProfileApps()", download)
        self.assertIn('if (!telegramInitData() || (device !== "android" && !iphone))', download)
        self.assertIn('var iphone = device === "ios" && isPlatformAvailable("ios");', download)
        self.assertIn("openProfileAppsSite();", download)
        self.assertIn('sendAndroidToChat("profile")', download)
        self.assertIn('event: "android_apk_to_chat"', download)
        self.assertIn('if event == "android_apk_to_chat":', main)
        self.assertIn('return {"ok": False, "error": "android_apk_send_failed"}', main)

        # The carousel owns only presentation, not subscriptions or saved progress.
        self.assertIn('var ORDER=pwa?["pro","hsk30"]:["apps","hsk30","pro"]', carousel)
        self.assertIn('TRIAL_LOADED&&trialEligible()', carousel)
        self.assertIn('App.startTrial("profile")', carousel)
        self.assertIn('App.goPay(', carousel)
        self.assertIn('openProfileCourseVersionBook()', carousel)
        book = course[course.index("function openProfileCourseVersionBook()"):
                      course.index("function maybeShowHsk30Promo()")]
        self.assertIn('courseTrackStatus(true)', book)
        self.assertIn('openHsk30PromoLevelPicker()', book)
        self.assertIn('if(currentCourseTrack()==="hsk30")', carousel)
        self.assertIn('root.setAttribute("role","region")', carousel)
        self.assertIn('root.setAttribute("aria-roledescription","carousel")', carousel)
        self.assertIn('role="group" aria-roledescription=', carousel)
        self.assertIn('min-height:170px', css)
        self.assertIn('"profile-carousel.js": "application/javascript"', main)
        self.assertIn('"profile-carousel.css": "text/css"', main)
        from scripts.i18n_baseline_guard import git_blob_sha1
        digest = git_blob_sha1(Path('app/static/course_v3_data/profile-carousel.js').read_bytes())[:12]
        self.assertRegex(course, r'/course_v3_data/profile-carousel\.js\?v=\d{8}-' + digest)

    def test_admin_has_app_promo_controls(self):
        html = Path("app/static/admin.html").read_text(encoding="utf-8")
        main = Path("app/main.py").read_text(encoding="utf-8")
        service = Path("app/services/desktop_app_promo_settings_service.py").read_text(
            encoding="utf-8"
        )

        self.assertIn("App reklamasi", html)
        self.assertIn('appPromoChipHtml("platform","macos","MacBook"', html)
        self.assertIn('appPromoChipHtml("platform","windows","Windows"', html)
        # Android endi ko'rsatiladi, ya'ni admin uni yoqib-o'chira olishi kerak.
        self.assertIn('appPromoChipHtml("platform","android","Android"', html)
        self.assertNotIn('appPromoChipHtml("platform","ios","Apple"', html)
        self.assertIn("data-app-promo-media-upload", html)
        self.assertIn("/api/admin-miniapp/desktop-promo/media", html)
        self.assertIn("/api/admin-miniapp/desktop-promo/save", html)
        self.assertIn("/uploads/app_promo/", main)
        self.assertIn("desktop_app_promo", main)
        self.assertIn("daily_limit=3", service)
        # Android chiqarilgan — standart holatda YOQILGAN. iOS'ga alohida ilova
        # yo'q, shuning uchun o'chiq: o'lik tugma chiqmasligi kerak.
        self.assertIn('"android": True', service)
        self.assertIn('"ios": False', service)
        # Admin tanlovini hech kim bekor qilmasin: bu qator har saqlashda
        # Android'ni o'chirib, chipni ishlamaydigan holga keltirgan edi.
        self.assertNotIn("platforms.android=false", html)


class DesktopPromoCooldownIsPerPlacementTests(unittest.TestCase):
    """Bir joyning promosi boshqasining navbatini yeb qo'ymasin.

    Klientda bitta `promo_seen` kaliti bor edi va uni HAR QANDAY promo
    yozardi. "Mini App ochilganda" kuniga 3 martagacha chiqadi, ya'ni u
    kalitni doim yangilab turardi va dars yakunidagi promo 14 kunlik
    sovishdan hech qachon chiqa olmasdi.
    """

    def setUp(self):
        self.js = (BASE / "desktop-download.js").read_text(encoding="utf-8")

    def test_the_cooldown_key_carries_the_placement(self):
        self.assertIn('storeNumber("promo_seen:" + source, Date.now())', self.js)
        self.assertIn('keys.push("promo_seen:" + source)', self.js)

    def test_the_check_is_told_which_placement_it_is_for(self):
        self.assertIn("function hasLocalPromoCooldown(source)", self.js)
        self.assertIn("hasLocalPromoCooldown(source)", self.js)

    def test_an_answered_download_still_silences_every_placement(self):
        # Odam yuklab olishni allaqachon so'ragan bo'lsa, uni hech qayerda
        # qayta bezovta qilmaymiz — bu kalit UMUMIY qoladi.
        self.assertIn('var keys = ["download_requested"];', self.js)


class SessionSlotGoesToTheLessonEndPromoTests(unittest.TestCase):
    """Sessiyada bitta promo — qaysi joy olgani eslab qolinadi.

    `promoSeenInSession` bitta umumiy bayroq edi va uni HAR QANDAY promo
    yoqardi. Endi o'rin manbasi bilan saqlanadi. Dars yakuni ilgari band
    o'ringa bir marta kira olardi; server platforma bo'yicha 14 kunlik
    sovish muddatini boshqargach (`AppPromoDecisionService`), bitta
    ko'rsatilgan promo shu muddatni boshlaydi — sessiyada ikkinchisi chiqmaydi.
    """

    def setUp(self):
        self.js = (BASE / "desktop-download.js").read_text(encoding="utf-8")

    def test_the_old_shared_flag_is_gone(self):
        self.assertNotIn("promoSeenInSession", self.js)

    def test_the_slot_remembers_which_placement_took_it(self):
        self.assertIn("sessionPromoSource: \"\",", self.js)
        self.assertIn("state.sessionPromoSource = source;", self.js)

    def test_an_occupied_slot_blocks_every_automatic_promo(self):
        self.assertIn("function sessionSlotAllows(source)", self.js)
        self.assertIn("    return !state.sessionPromoSource;\n", self.js)
        self.assertIn("!sessionSlotAllows(source) ||", self.js)
        # Dars yakuni ham band o'ringa kirmaydi: aks holda bitta sessiyada
        # ikkinchi promo 14 kunlik sovish muddati ichida chiqardi.
        self.assertNotIn(
            "state.sessionPromoSource !== PROMO_PRIORITY_SOURCE", self.js
        )


class ImmutableScriptsCarryTheirVersionTests(unittest.TestCase):
    """`?v=` ko'tarilmasa, o'zgarish foydalanuvchiga YETIB BORMAYDI.

    `ads.js` va `desktop-download.js` `immutable`, bir yillik cache bilan
    beriladi (`app/main.py`, STATIC_ASSET_HEADERS). 2026-09-15/16 dagi
    Android va promo tuzatishlari aynan shu sababdan hech kimga
    ko'rinmadi: fayllar o'zgardi, `?v=` esa avgustdagicha qoldi.

    Every HTML consumer must use the content hash of the actual script. An
    obsolete cache token fails even when another consumer has been refreshed.
    """

    def test_a_changed_script_forces_a_new_version(self):
        from scripts.i18n_baseline_guard import git_blob_sha1

        required = {
            "course-v3.html", "course_v3_memorize.html", "course_v3_mistakes.html",
            "course_v3_pronunciation.html", "course_v3_recognition.html", "course_v3_test.html",
        }
        for name in ("desktop-download.js", "ads.js"):
            with self.subTest(script=name):
                digest = git_blob_sha1((BASE / name).read_bytes())[:12]
                referenced = set()
                pattern = r'/course_v3_data/' + re.escape(name) + r'([^"\'<>\s]*)'
                for page in Path("app/static").glob("*.html"):
                    for suffix in re.findall(pattern, page.read_text(encoding="utf-8")):
                        referenced.add(page.name)
                        self.assertRegex(suffix, r'^\?v=\d{8}-' + digest + r'$',
                                         f"{page.name}: {name} cache token is stale")
                self.assertTrue(required.issubset(referenced),
                                f"{name}: missing consumers {sorted(required - referenced)}")


if __name__ == "__main__":
    unittest.main()
