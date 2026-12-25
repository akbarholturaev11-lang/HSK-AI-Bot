"""NXT-022: Android Play/Direct microinteractions that mirror the shared web ones.

Source contract only; the Compose code itself is compiled and unit-tested by
Android CI. These checks keep the three effects small and honest: they react to
a real press or a real server value, move only what is drawn, and add no new
state, request or text.
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "android/app/src/main/java/com/pomp/hskai"
NAV = (SRC / "core/navigation/MainScaffold.kt").read_text(encoding="utf-8")
CARDS = (SRC / "feature/lesson/LessonCards.kt").read_text(encoding="utf-8")
COURSE = (SRC / "feature/course/CourseScreen.kt").read_text(encoding="utf-8")


def body(src, signature):
    start = src.index(signature)
    nxt = src.find("\n@Composable", start + len(signature))
    return src[start: nxt if nxt != -1 else len(src)]


class AndroidTabIndicatorTests(unittest.TestCase):
    item = body(NAV, "private fun NavItem(")

    def test_selected_tab_colour_changes_over_the_web_150ms(self):
        self.assertIn("private const val NAV_TAB_COLOUR_MS = 150", NAV)
        self.assertEqual(3, self.item.count("animateColorAsState("))
        self.assertEqual(3, self.item.count("tween(NAV_TAB_COLOUR_MS)"))

    def test_tabs_keep_their_role_and_ripple(self):
        self.assertIn("role = Role.Tab", self.item)
        self.assertIn("indication = LocalIndication.current", self.item)

    def test_only_the_centre_button_scales_while_held(self):
        self.assertIn("if (pressed && tab.isCentre) 0.94f else 1f", self.item)
        self.assertIn("scaleX = centreScale", self.item)


class AndroidAnswerOptionPressTests(unittest.TestCase):
    row = body(CARDS, "private fun OptionRow(")

    def test_option_sinks_two_dp_like_the_web_opt_active(self):
        self.assertIn("private val OPTION_PRESS_DEPTH = 2.dp", CARDS)
        self.assertIn("if (pressed && enabled) OPTION_PRESS_DEPTH else 0.dp", self.row)
        self.assertIn("interactionSource = interaction", self.row)

    def test_only_the_drawn_surface_moves(self):
        # graphicsLayer translation keeps layout and the touch target where they are.
        self.assertIn("graphicsLayer { translationY = sink.toPx() }", self.row)
        self.assertNotIn("offset(y = sink", self.row)
        # Grading, state and semantics are untouched.
        self.assertIn("OptionState.CORRECT -> stringResource(R.string.cd_answer_correct, text)", self.row)
        self.assertIn("onClick = onClick,", self.row)


class AndroidVerifiedCounterTests(unittest.TestCase):
    chip = body(COURSE, "private fun StatChip(")

    def test_chips_take_the_server_progress_values(self):
        self.assertIn("map.progress.streak,", COURSE)
        # Owner, 2026-12-24: the gem with the XP total left the course header.
        self.assertNotIn("Icons.Filled.Diamond", COURSE)
        self.assertNotIn("map.progress.xp,", COURSE)

    def test_counts_up_only_when_the_total_grows(self):
        self.assertIn("rememberSaveable(key) { mutableStateOf(value) }", self.chip)
        self.assertIn("val ms = statCounterMillis(from, value)", self.chip)
        self.assertIn("if (to > from) {", COURSE)
        # The timing rule itself is covered by the JVM test StatCounterTest.
        self.assertIn("shown.snapTo(value.toFloat())", self.chip)

    def test_timing_matches_the_web_chips(self):
        self.assertIn("COUNTER_BASE_MS = 240f", COURSE)
        self.assertIn("COUNTER_PER_STEP_MS = 8f", COURSE)
        self.assertIn("COUNTER_MAX_MS = 700", COURSE)

    def test_screen_readers_hear_the_final_value(self):
        self.assertIn('contentDescription = "$label: $value"', self.chip)

    def test_no_new_text_or_requests(self):
        for src in (self.chip, AndroidTabIndicatorTests.item, AndroidAnswerOptionPressTests.row):
            self.assertNotIn("viewModelScope", src)
            self.assertNotRegex(src, r"\b\w+Api\b")
            self.assertNotIn("stringResource(R.string.nxt", src)


if __name__ == "__main__":
    unittest.main()
