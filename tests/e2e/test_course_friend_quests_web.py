"""The week with a friend and tomorrow's double XP on both learner web hosts, with the real page and a mocked server.

The page behind the tile: a friend is asked, asks, answers, studies, is reminded; the shared chest opens. Nothing
here decides a rule: the server's answer is drawn. No account data, no production request. `QUESTS_REVIEW_DIR`
keeps the screenshots.
"""
import json
from urllib.parse import urlsplit

import pytest

from tests.e2e.test_course_quests_web import MONDAY, ORIGIN, PATHS, Web, browser, done  # noqa: F401

REF = {name: f"{number:032x}" for number, name in enumerate(("Madina", "Sherzod", "Дилноза"), 1)}


def person(name, *, avatar="", streak=0, today=False):
    return {"person_ref": REF[name], "name": name, "avatar_key": avatar, "state": "friend", "weekly_xp": 90,
            "streak": streak, "studied_today": today}


PEOPLE = [person("Madina", avatar="panda_cheer", streak=12, today=True), person("Sherzod", streak=3), person("Дилноза")]


class Two(Web):
    """The quests server with friends to study with. `week` stays the Panda's until somebody agrees."""

    def __init__(self, browser, host, *, friends=None, double="earn", with_=None, **kwargs):
        self.friends, self.double, self.asked, self.refuse = friends, double, [], {}
        self.with_ = with_
        super().__init__(browser, host, **kwargs)

    def quests(self):
        answer = {**super().quests(), "double": {"state": self.double, "seconds_left": 5 * 3600 + 60}}
        if self.with_:
            answer["week"].update(panda=0, pace=0, **self.with_)
        elif self.friends:
            answer["friends"] = self.friends
        return answer

    def give(self, chest, day):
        answer = super().give(chest, day)
        if self.with_ and chest == "week":
            self.with_["chest"] = "opened"
            answer["quests"] = self.quests()
        return answer

    def serve(self, route):
        path = urlsplit(route.request.url).path.replace("/api/v3/pwa/", "/api/v3/")
        if path == "/api/v3/quests/friend":
            body = json.loads(route.request.post_data)
            self.asked.append(body)
            action = body["action"]
            if action in self.refuse:
                status, code = self.refuse[action]
                return route.fulfill(status=status, json={"ok": False, "error": code})
            return route.fulfill(json=self.command(action, body))
        if path == "/api/v3/notifications":
            return route.fulfill(json={"ok": True, "notifications": [
                {"id": 3, "key": "friend_nudge_go", "title": "加油！", "action": "rating", "body": "Do'stingizdan: olg'a!",
                 "created_at": "2026-12-22T10:00:00+00:00"}]}, headers={"X-HSK-PWA-User-ID": "31"})
        if path == "/api/v3/account-notices":
            return route.fulfill(json={"ok": True, "notices": [], "payment_reviews": [], "payment_action": None},
                                 headers={"X-HSK-PWA-User-ID": "31"})
        return super().serve(route)

    def command(self, action, body):
        if action == "partners":
            return {"ok": True, "people": PEOPLE}
        who = next((p for p in PEOPLE if p["person_ref"] == body.get("person_ref")), None)
        if action == "offer":
            self.friends = {"can_offer": False, "waiting": who, "invites": []}
        elif action == "cancel":
            self.friends = OPEN
        elif action == "decline":
            self.friends = {**self.friends, "invites": self.friends["invites"][1:]}
        elif action == "accept":
            self.with_ = shared(who, me=0, xp=0)
            return {"ok": True, "started": who, "quests": self.quests()}
        elif action == "nudge":
            self.with_["friend"]["can_nudge"] = False
        return {"ok": True, "quests": self.quests()}

    def section(self):
        return self.page.locator("#quests .qs-sec h2").inner_text()

    def texts(self, selector):
        return self.page.eval_on_selector_all(selector, "all => all.map(e => e.innerText.trim())")

    def buttons(self):
        return self.texts("#quests .qs-week .qs-btn")


OPEN = {"can_offer": True, "waiting": None, "invites": []}


def shared(friend, *, me=215, xp=190, goal=600, chest="locked", can_nudge=True, start=MONDAY):
    return {"start": start, "goal": goal, "me": me, "chest": chest, "friend": {
        **{key: friend[key] for key in ("person_ref", "name", "avatar_key", "studied_today")}, "xp": xp,
        "can_nudge": can_nudge and not friend["studied_today"]}}


def asks(*names):
    return {"can_offer": False, "waiting": None, "invites": [{**next(p for p in PEOPLE if p["name"] == n), "goal": 600}
                                                             for n in names]}


@pytest.fixture(params=["telegram", "pwa"])
def two(request, browser):  # noqa: F811
    opened = []

    def make(**kwargs):
        opened.append(Two(browser, request.param, **kwargs))
        return opened[-1]

    yield make
    for it in opened:
        it.close()


def test_a_friend_is_chosen_asked_and_the_question_can_be_taken_back(two):
    it = two(friends=OPEN)
    it.open_page()
    assert it.section().lower() == "hafta vazifasi" and it.buttons() == ["Do'st bilan boshlash"]
    it.shot("friend-open")
    it.page.locator("#quests .qs-btn").click()
    rows = it.page.locator("#sheet .qs-pick")
    rows.nth(2).wait_for()
    assert it.asked == [{"action": "partners"}]
    assert [row.get_attribute("aria-checked") for row in rows.all()] == ["true", "false", "false"]
    assert rows.first.inner_text().split() == ["Madina", "12", "Bugun", "o'qidi"]
    assert it.page.locator("#sheet .qs-pick .pwa-avatar-art").count() == 1  # her own avatar
    it.shot("friend-choose")
    rows.nth(1).click()
    assert [row.get_attribute("aria-checked") for row in rows.all()] == ["false", "true", "false"]
    it.page.locator("#sheet .qs-btn").click()
    it.page.locator("#quests .qs-wait").wait_for()
    assert it.asked[1:] == [{"action": "offer", "person_ref": REF["Sherzod"]}]
    assert it.page.locator("#toast").inner_text() == "Taklif yuborildi"
    assert it.page.locator("#sheet.on").count() == 0 and it.buttons() == []
    assert it.texts("#quests .qs-wait span") == ["Sherzod: javob kutilmoqda"]
    assert it.section().lower() == "hafta vazifasi"  # the Panda studies on meanwhile
    it.shot("friend-waits")
    it.page.get_by_role("button", name="Taklifni bekor qilish").click()
    it.page.locator("#quests .qs-wait").wait_for(state="detached")
    assert it.asked[-1] == {"action": "cancel"} and it.buttons() == ["Do'st bilan boshlash"]


def test_a_friends_question_calls_from_the_tile_and_starts_the_shared_week(two):
    it = two(friends=asks("Madina", "Sherzod"), chest=None)
    assert it.page.locator(".qst-n").inner_text() == "2"
    assert "Madina sizni birga o'qishga chaqiryapti" in it.page.locator(".qst").get_attribute("aria-label")
    it.shot("friend-map")
    it.open_page()
    assert it.section().lower() == "do'st vazifasi" and it.buttons() == ["Rad etish", "Qabul qilish"]
    assert it.texts("#quests .qs-week .qs-goal")[0].split("\n") == ["Madina sizni birga o'qishga chaqiryapti", "Hafta oxirigacha 600 XP"]
    assert it.page.locator("#quests .qs-scene [class^=hc-], #quests .qs-scene [class^=hp-]").count() == 0  # people, not the Panda
    it.shot("friend-asks")
    it.page.locator("#quests .qs-btn").first.click()
    it.page.get_by_text("Sherzod sizni birga o'qishga chaqiryapti").wait_for()
    assert it.page.locator(".qst-n").inner_text() == "1"
    it.page.locator("#quests .qs-btn").nth(1).click()
    assert it.opened_text() == ["Do'st vazifasi boshlandi!"]
    assert it.texts("#qs-over .qs-duo b") == ["Siz", "Sherzod"]
    assert it.page.locator("#qs-over .qs-btn").inner_text() == "Vazifani ko'rish"
    it.shot("friend-begins")
    assert it.asked == [{"action": "decline", "person_ref": REF["Madina"]}, {"action": "accept", "person_ref": REF["Sherzod"]}]
    it.page.locator("#qs-over .qs-btn").click()
    assert it.section().lower() == "do'st vazifasi" and it.page.locator(".qst-n").count() == 0
    assert it.texts("#quests .qs-share em") == ["0 XP", "0 XP"]


def test_both_shares_and_one_reminder(two):
    it = two(with_=shared(PEOPLE[1]))
    it.open_page()
    assert it.texts("#quests .qs-share b") == ["Siz", "Sherzod"] and it.texts("#quests .qs-share em") == ["215 XP", "190 XP"]
    assert it.texts("#quests .qs-week .qs-goal") == ["Birga 600 XP to'plang"]
    bar = it.page.locator("#quests .qs-week [role=progressbar]")
    assert [bar.get_attribute("aria-valuenow"), bar.get_attribute("aria-valuemax")] == ["405", "600"]
    assert "友" in it.page.locator("#quests .qs-week .qs-end").inner_html()
    it.shot("friend-week")
    assert it.buttons() == ["Eslatish"]
    it.page.locator("#quests .qs-btn").click()
    lines = it.page.locator("#sheet .qs-lines button")
    assert lines.count() == 4
    assert it.texts("#sheet .qs-bubble b") == ["加油！"]
    it.shot("friend-remind")
    lines.nth(3).click()
    assert it.texts("#sheet .qs-bubble b, #sheet .qs-bubble span") == ["我等你。", "Sizni kutyapman"]
    assert [one.get_attribute("aria-checked") for one in lines.all()] == ["false", "false", "false", "true"]
    it.page.locator("#sheet .qs-btn").click()
    it.page.locator("#toast.on").wait_for()
    assert it.asked == [{"action": "nudge", "line": "waiting"}]
    assert it.page.locator("#toast").inner_text() == "Eslatma yuborildi" and it.buttons() == []


@pytest.mark.parametrize("me,xp,lead", [(600, 0, "Sherzod hali o'qimadi. Bitta dars yetadi."), (0, 640, "Endi siz bitta dars o'ting.")])
def test_a_full_goal_waits_for_the_one_who_did_not_study(two, me, xp, lead):
    it = two(with_=shared(PEOPLE[1], me=me, xp=xp))
    it.open_page()
    assert it.texts("#quests .qs-week .qs-goal") == ["Maqsad to'ldi!"] and it.texts("#quests .qs-lead") == [lead]
    assert it.page.locator("#quests .qs-end.locked").count() == 1
    it.shot(f"friend-full-{me}")


def test_the_shared_chest_opens_between_the_two(two):
    it = two(with_=shared(PEOPLE[0], me=330, xp=270, chest="ready", can_nudge=False), chest=None, motion="no-preference")
    assert it.page.locator(".qst-n").inner_text() == "1"
    it.open_page()
    assert it.texts("#quests .qs-week .qs-goal") == ["Birga uddaladingiz!"] and it.buttons() == ["Sandiqni ochish"]
    assert it.texts("#quests .qs-share small") == ["Bugun o'qidi"]
    it.shot("friend-done")
    it.page.locator("#quests .qs-btn").click()
    it.page.locator("#qs-over.wait .qs-duo").wait_for()
    assert it.opened_text() and it.calls[0][:2] == ("week", MONDAY)
    it.page.wait_for_function("() => document.querySelector('#qs-over .qs-txt b').textContent === '+20 XP'")
    assert it.texts("#qs-over .qs-duo b") == ["Siz", "Madina"]
    assert it.page.locator("#qs-over .qs-art > svg [class^=hp-]").count() == 0  # the Panda is not in this one
    it.shot("friend-prize")
    it.page.locator("#qs-over .qs-btn").click()
    assert it.page.locator("#quests .qs-end.opened").count() == 1 and it.buttons() == []


def test_back_closes_the_sheet_before_the_page(two):
    it = two(friends=OPEN)

    def back():
        if it.host == "telegram":
            it.page.evaluate("Telegram.WebApp.BackButton.press()")
        else:
            it.page.go_back()

    it.open_page()
    it.page.locator("#quests .qs-btn").click()
    it.page.locator("#sheet .qs-pick").first.wait_for()
    back()
    it.page.wait_for_function("() => !document.querySelector('#sheet.on')")
    assert it.page.locator("#quests").count() == 1
    back()
    it.page.locator("#quests").wait_for(state="detached")
    assert it.page.evaluate("SCREEN") == "course"


@pytest.mark.parametrize("status,text,maps", [(409, "Hozir bo'lmaydi", 1), (503, None, 0)])
def test_a_refused_question_says_so_and_shows_what_is_true(two, status, text, maps):
    it = two(friends=OPEN)
    it.open_page()
    it.page.locator("#quests .qs-btn").click()
    it.page.locator("#sheet .qs-pick").first.wait_for()
    it.refuse["offer"] = (status, "friend_quest_unavailable")
    before = it.maps
    it.page.locator("#sheet .qs-btn").click()
    it.page.locator("#toast.on").wait_for()
    said = it.page.locator("#toast").inner_text()
    assert said == text if text else said
    it.page.wait_for_timeout(300)
    assert it.maps == before + maps and it.page.locator("#sheet.on").count() == 0
    assert it.buttons() == ["Do'st bilan boshlash"]


@pytest.mark.parametrize("lang,rows", [
    ("uz", ["Bugun dars o'ting: ertaga 2×\u00a0XP", "Ertangi birinchi dars: 2×\u00a0XP", "Bugungi birinchi dars: 2×\u00a0XP"]),
    ("ru", ["Пройдите урок сегодня: завтра 2×\u00a0XP", "Первый урок завтра: 2×\u00a0XP", "Первый урок сегодня: 2×\u00a0XP"]),
    ("tj", ["Имрӯз дарс гузаред: фардо 2×\u00a0XP", "Дарси якуми фардо: 2×\u00a0XP", "Дарси якуми имрӯз: 2×\u00a0XP"])])
def test_tomorrows_double_xp_has_one_row_and_a_mark_on_the_lesson(two, lang, rows):
    it = two(lang=lang, chest=None, plan=done())
    it.open_page()
    for state, text in zip(("earn", "locked", "ready"), rows):
        it.page.evaluate("state => { MAP.quests.double.state = state; renderCourse(); HskQuests.refresh() }", state)
        assert it.texts("#quests .qs-double > span:nth-of-type(1)") == [text]
        assert it.page.locator("#quests .qs-double .qs-time").count() == (state == "ready")
        marks = it.page.locator("#s-course .tnode .qs-x2")
        assert marks.count() == (state == "ready")
        it.shot(f"double-{state}")
    assert marks.locator("..").get_attribute("aria-label").endswith(", 2× XP")
    it.page.evaluate("HskQuests.close()")
    it.shot("double-map")


def test_the_lesson_result_names_the_double_xp(two):
    it = two(plan=done())
    show = """x2 => { Object.assign(Flow, {graded: 10, correct: 9, startedAt: Date.now() - 90000});
        App.showLevelUp('lesson', {ok: true, gamification: {awarded_xp: 24, double_xp: x2}}) }"""
    it.page.evaluate(show, {"xp": 12, "tomorrow": True})
    it.page.locator("#levelup.on").wait_for()
    text = it.page.locator("#lu-stage").inner_text()
    assert "2× XP" in text.split("24")[0] + text.split("24")[1][:12] and "Ertaga birinchi dars 2×\u00a0XP" in text
    it.shot("double-result")
    it.page.evaluate("App.closeLevelUp()")
    it.page.evaluate(show, None)
    it.page.locator("#levelup.on").wait_for()
    assert "2×" not in it.page.locator("#lu-stage").inner_text()


def test_the_bots_button_opens_the_page_once(two):
    it = two(friends=OPEN)
    it.page.goto(f"{ORIGIN}{PATHS[it.host]}?lang=uz&quests=1", wait_until="domcontentloaded")
    it.page.locator("#quests .qs-week").wait_for()
    assert "quests" not in it.page.evaluate("location.search")


def test_a_notice_opens_the_page_with_what_is_true_now(two):
    it = two(friends=None)
    it.with_ = shared(PEOPLE[1])
    maps = it.maps
    it.page.evaluate("window.HskPwaInbox ? HskPwaInbox.open() : null")
    row = it.page.locator(".hsk-pwa-notice-row", has_text="加油！")
    if it.host == "telegram" and not row.count():
        it.page.evaluate("openQuests(true)")
    else:
        row.click()
    it.page.get_by_text("Birga 600 XP to'plang").wait_for()
    assert it.maps == maps + 1 and it.section().lower() == "do'st vazifasi"


@pytest.mark.parametrize("width,theme,lang", [(320, None, "uz"), (320, None, "ru"), (320, None, "tj"), (390, "dark", "ru"), (1100, None, "uz")])
def test_nothing_of_the_shared_week_is_cut_off(two, width, theme, lang):
    fits = """selector => { const p = document.querySelector(selector); return [p.scrollWidth <= p.clientWidth,
        [...p.querySelectorAll("button")].filter(b => b.offsetParent).every(b => b.offsetHeight >= 44),
        [...p.querySelectorAll(".qs-btn,.qs-goal,.qs-double,.qs-wait,.qs-bubble div")].every(b => b.scrollWidth <= b.clientWidth)] }"""
    long = {**PEOPLE[1], "name": "Абдулмуҳаммадҷон Саидзода"}
    it = two(width=width, lang=lang, theme=theme, friends={**OPEN, "invites": [{**long, "goal": 600}]}, double="ready", plan=done())
    it.shot(f"friend-map-{width}")
    it.open_page()
    it.shot(f"friend-asks-{width}")
    assert it.page.evaluate(fits, "#quests") == [True] * 3
    for friends in ({**OPEN}, {**OPEN, "can_offer": False, "waiting": long}):
        it.page.evaluate("friends => { MAP.quests.friends = friends; HskQuests.refresh() }", friends)
        assert it.page.evaluate(fits, "#quests") == [True] * 3
    it.with_ = shared(long, me=600, xp=0)
    it.page.evaluate("quests => { MAP.quests = quests; HskQuests.refresh() }", it.quests())
    assert it.page.evaluate(fits, "#quests") == [True] * 3
    it.shot(f"friend-week-{width}")
    it.page.locator("#quests .qs-btn.light").click()
    it.page.wait_for_timeout(300)
    it.shot(f"friend-remind-{width}")
    assert it.page.evaluate(fits, "#sheet") == [True] * 3
    it.page.evaluate("App.closeSheet(); HskQuests.choose()")
    it.page.locator("#sheet .qs-pick").first.wait_for()
    assert it.page.evaluate(fits, "#sheet") == [True] * 3
    it.page.evaluate("App.closeSheet()")
