"""One earned chest opens by itself after a lesson (owner, 2026-12-25).

Until then an earned chest was only a button on the course, and the chest of the
path was gone with the next lesson. On both web hosts, with the real page and a
mocked server: the
plan's chest goes before the path's, one chest comes after one lesson, the next
part's sheet waits for it, and a chest that cannot open never holds the learner.
The hearts, which changed nothing, are gone, and a wrong answer names the word.
"""
import json
from urllib.parse import urlsplit

import pytest

pytest.importorskip("playwright.sync_api")

from tests.e2e import test_course_quests_web as quests  # noqa: E402
from tests.e2e.test_course_quests_web import FIRST, browser  # noqa: E402,F401

FINISH = """() => {
  window._pendingStreak = null; window._pendingLessonEndAd = 0; window._pendingDesktopLessonPromo = 0;
  window._pendingCheckpointNextIdx = allLessons().findIndex(l => l.status === 'current');
  App.showLevelUp('lesson', {ok: true, gamification: {awarded_xp: 20}}, {src: 1});
}"""


class Web(quests.Web):
    """The quests page with the chest of the path, which has a call of its own."""

    def __init__(self, *args, path_chest=False, path_reply=None, **kwargs):
        self.path_chest, self.path_reply, self.path_calls = path_chest, path_reply, 0
        super().__init__(*args, **kwargs)

    def map(self):
        payload = super().map()
        payload["progress"]["reward_chest"] = {"ready": self.path_chest, "progress": 30, "next_xp": 0}
        return payload

    def serve(self, route):
        if not urlsplit(route.request.url).path.endswith("/reward-chest/open"):
            super().serve(route)
            return
        self.path_calls += 1
        if self.path_reply:
            route.fulfill(status=self.path_reply, json={"ok": False, "error": "reward_chest_not_ready"})
            return
        self.path_chest = False
        route.fulfill(json={"ok": True, "reward_type": "freeze", "reward_value": 1, "xp": 2371,
                            "streak_freezes": {"count": 1, "max": 2, "days": []},
                            "reward_chest": {"ready": False, "progress": 71, "next_xp": 9}})

    def finish_lesson(self):
        self.page.evaluate(FINISH)
        self.page.locator("#lu-cta").click()

    @property
    def next_part(self):
        return self.page.locator("#sheet.on")


@pytest.fixture(params=list(quests.PATHS))
def web(request, browser):  # noqa: F811
    made = []

    def make(**kwargs):
        made.append(Web(browser, request.param, **kwargs))
        return made[-1]

    yield make
    for item in made:
        item.close()


def test_the_plans_chest_opens_after_the_lesson_and_the_next_part_waits(web):
    it = web(chest=FIRST, path_chest=True)
    it.finish_lesson()
    it.page.locator("#qs-over .qs-btn").wait_for()
    assert it.page.locator("#qs-over").inner_text().startswith("+5 XP")
    assert [call[0] for call in it.calls] == ["first"] and it.next_part.count() == 0
    it.page.locator("#qs-over .qs-btn").click()
    it.next_part.wait_for()
    # One chest after one lesson: the path's waits for the next one.
    assert it.path_calls == 0 and it.page.locator("#qs-over").count() == 0
    it.page.evaluate("App.closeSheet()")
    it.finish_lesson()
    it.page.wait_for_function("document.querySelector('#chestxp') && document.querySelector('#levelup').classList.contains('on')")
    assert it.page.locator("#chestxp").inner_text() == "+1 muzlatish"
    assert it.path_calls == 1 and it.next_part.count() == 0
    it.page.locator("#lu-cta").click()
    it.next_part.wait_for()
    assert it.page.evaluate("MAP.progress.streak_freezes.count") == 1


def test_without_a_chest_the_next_part_comes_at_once(web):
    it = web(chest=None)
    it.finish_lesson()
    it.next_part.wait_for()
    assert it.calls == [] and it.path_calls == 0


@pytest.mark.parametrize("kwargs", [dict(chest=None, path_chest=True, path_reply=409), dict(chest=FIRST)])
def test_a_chest_that_does_not_open_never_holds_the_learner(web, kwargs):
    it = web(**kwargs)
    if kwargs["chest"]:
        it.reply = (503, "quests_unavailable")
    it.finish_lesson()
    it.next_part.wait_for()
    assert it.path_calls + len(it.calls) == 1
    assert it.page.locator("#qs-over").count() == 0
    assert not it.page.evaluate("document.querySelector('#levelup').classList.contains('on')")


def test_the_waiting_chest_of_the_path_shows_itself_once(web):
    it = web(chest=None, path_chest=True)
    assert it.page.locator(".node.chest.ready").count() == 1
    assert it.page.locator(".node.chest").count() > 1
    it.page.locator(".node.chest.ready").click()
    it.page.locator("#chestxp").wait_for()
    it.page.locator("#lu-cta").click()
    it.page.wait_for_function("!document.querySelector('#levelup').classList.contains('on')")
    assert it.page.locator(".node.chest.ready").count() == 0
    assert it.next_part.count() == 0


def test_a_wrong_answer_names_the_word_and_there_are_no_hearts(web):
    it = web(chest=None)
    said = it.page.evaluate("""() => {
      const right = {uz: 'sen (birlik)'}, wrong = {uz: 'yaxshi'};
      const say = explanation => wrongNote({options: [wrong, right], correct_index: 1, explanation}, "To'g'ri javob: sen (birlik)");
      return [say({uz: '你 = sen (birlik) (nǐ)'}), say({uz: 'Bitta odamga aytiladi.'}), say(null)];
    }""")
    assert said == ["你 = sen (birlik) (nǐ)", "To'g'ri javob: sen (birlik) · Bitta odamga aytiladi.", "To'g'ri javob: sen (birlik)"]
    assert it.page.locator(".ftop .ti-heart").count() == 0
    assert json.loads(it.page.evaluate("JSON.stringify([typeof HP, typeof oneHeartText])")) == ["undefined", "undefined"]
