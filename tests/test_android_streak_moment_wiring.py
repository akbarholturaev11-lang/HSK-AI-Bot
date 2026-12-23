"""Every Android activity that shows a streak moment sends its answers to the server.

The day-1 screen after Starter 0 lives in an activity of its own. With a wiring
of its own it would draw «Ertaga 19:40 da!» and quietly drop the learner's time.
"""
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "android/app/src/main/java/com/pomp/hskai"


def test_one_wiring_of_the_streak_moments_for_every_activity():
    texts = {path.relative_to(MAIN).as_posix(): path.read_text(encoding="utf-8") for path in MAIN.rglob("*.kt")}
    shows = {name for name, text in texts.items() if "ProvideStreakMoments(streakMoments)" in text}
    assert shows == {"MainActivity.kt", "feature/foundation/FoundationActivity.kt"}
    for name in shows:
        assert "val streakMoments = app.streakMoments()" in texts[name], name
    built = {name for name, text in texts.items() if "StreakMomentEnvironment = StreakMomentEnvironment(" in text
             or "= StreakMomentEnvironment(\n" in text}
    assert built == {"feature/moments/AppStreakMoments.kt"}
    wiring = texts["feature/moments/AppStreakMoments.kt"]
    assert "studyPreferencesRepository.studyTime(change)" in wiring
    assert "studyPreferencesRepository.reportMoment(key, action, days)" in wiring


def test_the_home_cards_hear_about_starter_zero_at_once():
    text = (MAIN / "feature/foundation/FoundationActivity.kt").read_text(encoding="utf-8")
    assert "if (state.completed) app.applicationScope.launch { app.widgetCoordinator.refresh() }" in text
