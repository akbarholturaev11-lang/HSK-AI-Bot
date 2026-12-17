"""Cold-launch Golden Logo sound/haptic parity for Telegram and native Android."""

import hashlib
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "app" / "static"
ANDROID = ROOT / "android" / "app"
MINI = (STATIC / "course-v3.html").read_text(encoding="utf-8")
BRAND = (ANDROID / "src/main/java/com/pomp/hskai/core/design/components/HskBrandLoader.kt").read_text(encoding="utf-8")
FEEDBACK = (ANDROID / "src/main/java/com/pomp/hskai/core/design/components/HskLaunchFeedback.kt").read_text(encoding="utf-8")
EXPECTED_AUDIO_HASH = "293d88755db6c5ae78cb2f10bf22b25eeb603e5995a9a6252439a414fab4edd8"
# Owner, 2026-12-16 (NXT-019): the Mini App plays the 2,920 ms timeline in one
# second like Android, so its stylesheet and haptics hold timeline ms x 1000/2920.
TIMELINE_MS = 2920
PLAY_MS = 1000


def real_ms(timeline_ms):
    return round(timeline_ms * PLAY_MS / TIMELINE_MS)


class LaunchFeedbackContractTests(unittest.TestCase):
    def test_same_real_golden_logo_audio_is_bundled_on_both_platforms(self):
        mini = (STATIC / "assets/hsk-launch-gold.mp3").read_bytes()
        android = (ANDROID / "src/main/res/raw/hsk_launch_gold.mp3").read_bytes()
        self.assertEqual(mini, android)
        self.assertTrue(mini.startswith(b"ID3"))
        self.assertEqual(hashlib.sha256(mini).hexdigest(), EXPECTED_AUDIO_HASH)

    def test_mini_only_plays_on_actual_cold_launch(self):
        self.assertIn("if(returning){root.classList.add", MINI)
        self.assertIn('launchAudio=new Audio("/assets/hsk-launch-gold.mp3?v=20261013")', MINI)
        self.assertIn('!motionReduced&&document.visibilityState!=="hidden"', MINI)
        self.assertIn('playRequest.catch(function(){})', MINI)
        self.assertIn("if(INIT_DATA&&tg&&tg.platform)try{", MINI)
        self.assertIn('function stopLaunchEffects()', MINI)
        self.assertIn('launchAudio.pause()', MINI)
        self.assertIn(f'launchPulse("light")}},{real_ms(570)})', MINI)
        self.assertIn(f'launchPulse("medium")}},{real_ms(1910)})', MINI)
        # The launch never waits for the course (its skeleton does) and the
        # chime is not cut when the one-second launch closes.
        self.assertIn("setTimeout(close,motionReduced?250:1000);", MINI)
        self.assertNotIn("safetyTimer", MINI)
        self.assertNotIn("stopLaunchEffects();root.classList.add", MINI)

    def test_android_startup_only_and_respects_device_controls(self):
        activity = (ANDROID / "src/main/java/com/pomp/hskai/MainActivity.kt").read_text(encoding="utf-8")
        manifest = (ANDROID / "src/main/AndroidManifest.xml").read_text(encoding="utf-8")
        self.assertIn("SplashScreen(onLaunchSplashAnimationFinished)", activity)
        self.assertIn("LaunchedEffect(launch)", BRAND)
        self.assertIn("if (!launch) return@LaunchedEffect", BRAND)
        self.assertIn("feedback.play()", BRAND)
        # The haptics land on the 570/1910 ms beats of the one-second launch.
        self.assertIn("delay(launchRealMillis(570f))", BRAND)
        self.assertIn("delay(launchRealMillis(1910f) - launchRealMillis(570f))", BRAND)
        # The chime outlasts the launch: it releases itself instead of being cut.
        self.assertIn("setOnCompletionListener { this@HskLaunchFeedback.release() }", FEEDBACK)
        self.assertIn("R.raw.hsk_launch_gold", FEEDBACK)
        self.assertIn("AudioManager.RINGER_MODE_NORMAL", FEEDBACK)
        self.assertIn("Settings.System.HAPTIC_FEEDBACK_ENABLED", FEEDBACK)
        self.assertIn('android.permission.VIBRATE', manifest)

    def test_android_launch_uses_mini_app_frame_accurate_timeline(self):
        # A single absolute clock means no device-dependent chained spring delays.
        # Android plays the Mini App's 2,920 ms timeline in one second (owner,
        # 2026-12-06): every beat keeps its place, the whole launch is faster.
        self.assertIn("internal const val LAUNCH_TIMELINE_MS = 2920f", BRAND)
        self.assertIn("internal const val LAUNCH_PLAY_MS = 1000", BRAND)
        self.assertIn("elapsedMs.animateTo(LAUNCH_TIMELINE_MS", BRAND)
        self.assertIn("tween(LAUNCH_PLAY_MS, easing = LinearEasing)", BRAND)
        self.assertNotIn("spring(", BRAND)
        for marker in (
            "launchPhase(elapsedMs, 0f, 520f",
            "launchPhase(elapsedMs, 80f, 530f",
            "launchPhase(elapsedMs, 570f, 240f",
            "launchPhase(elapsedMs, 1170f, 900f",
            "launchPhase(elapsedMs.value, 1330f, 620f",
            "launchPhase(elapsedMs.value, 1410f, 560f",
            "launchPhase(elapsedMs.value, 1910f, 900f",
        ):
            self.assertIn(marker, BRAND, marker)
        self.assertIn("Modifier.offset(y = (-29).dp)", BRAND)
        self.assertIn(".offset(y = 88.dp)", BRAND)
        self.assertIn("Brush.linearGradient(listOf(Color(0xFFF0614C), Color(0xFFC02F32)))", BRAND)
        self.assertIn("Brush.radialGradient(", BRAND)
        self.assertIn("fontSize = 25.sp", BRAND)
        self.assertIn("letterSpacing = 2.7.sp", BRAND)
        # These values must stay aligned with the Mini App stylesheet, which
        # plays the same timeline in one second: every beat keeps its place.
        self.assertIn("internal const val LAUNCH_PLAY_MS = 1000", BRAND)
        for name, duration, delay in (
            ("hsk-launch-flat-weave", 520, None),
            ("hsk-launch-diagonal-weave", 530, 80),
            ("hsk-launch-crossing-reveal", 240, 570),
            ("hsk-launch-settle", 280, 890),
            ("hsk-launch-turn", 900, 1170),
            ("hsk-launch-brand-rise", 620, 1330),
            ("hsk-launch-book-rise", 560, 1410),
            ("hsk-launch-gold-wave", 900, 1910),
        ):
            self.assertRegex(MINI, rf"{name} {real_ms(duration)}ms [^;}}]*"
                             + (rf"{real_ms(delay)}ms" if delay is not None else ""), name)

    def test_one_golden_logo_is_held_until_loading_finishes_without_replay(self):
        activity = (ANDROID / "src/main/java/com/pomp/hskai/MainActivity.kt").read_text(encoding="utf-8")
        # The main Golden Logo animates once. Other loading states reuse its
        # completed final frame, never the former second breathing loader.
        self.assertIn("SplashScreen(onLaunchSplashAnimationFinished)", activity)
        self.assertIn("private fun LaunchWaitScreen()", activity)
        self.assertIn("HskBrandLoader(launch = true, holdLaunchFrame = true)", activity)
        self.assertNotIn("SplashScreen()", activity)
        self.assertIn("holdLaunchFrame: Boolean = false", BRAND)
        self.assertIn("Animatable(if (launch && holdLaunchFrame) LAUNCH_TIMELINE_MS else 0f)", BRAND)
        self.assertIn("elapsedMs.snapTo(LAUNCH_TIMELINE_MS)", BRAND)
        self.assertIn("if (holdLaunchFrame) return@LaunchedEffect", BRAND)
        self.assertIn("feedback.pulse(strong = false)", BRAND)
        self.assertIn("feedback.pulse(strong = true)", BRAND)
        self.assertIn("VibratorManager::class.java", FEEDBACK)

    def test_android_starting_window_does_not_flash_duplicate_logo(self):
        # Android's static starting window should not display a finished logo
        # before the Compose knot assembly begins.
        splash = (ANDROID / "src/main/res/drawable/splash_window_background.xml").read_text(encoding="utf-8")
        self.assertIn('@color/pomp_paper', splash)
        self.assertNotIn('@drawable/ic_launcher_foreground', splash)
        self.assertNotIn('92dp', splash)

    def test_android_release_version_does_not_regress(self):
        gradle = (ANDROID / "build.gradle.kts").read_text(encoding="utf-8")
        name = re.search(r'val appVersionName = "(\d+)\.(\d+)\.(\d+)"', gradle)
        code = re.search(r"val appVersionCode = (\d+)", gradle)
        self.assertIsNotNone(name)
        self.assertIsNotNone(code)
        # Baseline recorded after the Golden Logo release; later releases advance.
        self.assertGreaterEqual(tuple(map(int, name.groups())), (1, 7, 13))
        self.assertGreaterEqual(int(code.group(1)), 44)


if __name__ == "__main__":
    unittest.main()
