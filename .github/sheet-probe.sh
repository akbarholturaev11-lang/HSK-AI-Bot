#!/usr/bin/env bash
# Temporary: removed before the pull request.
L=com.google.android.apps.nexuslauncher; status=0; F=app/src/androidTest/java/com/pomp/hskai/core/testing/WindowRoots.kt
focus() { adb shell dumpsys window displays | grep -m1 mCurrentFocus | sed 's/^ */  '"$1"': /'; }
if [ "$COPY" -le 3 ]; then git fetch -q --depth 1 origin main; git checkout FETCH_HEAD -- $F; echo "=== CONTROL: the helper as it is on main"; else echo "=== WITH THE FIX"; fi
./gradlew --no-daemon assembleDirectDebug assembleDirectDebugAndroidTest || exit 1
adb logcat -G 16M; adb root; sleep 3; adb wait-for-device
# What a slow boot does: a key arrives while the launcher has no window yet. The launcher then goes on
# normally, and its dialog stays.
provoke() {
  for wait in 0.3 0.6 0.1 0.9 0.4 1.3 0.2 0.7; do
    adb shell input keyevent KEYCODE_HOME; sleep 2; adb logcat -c
    timeout 60 adb shell "am force-stop $L; n=0; while [ -z \"\$(pidof $L)\" ] && [ \$n -lt 200 ]; do n=\$((n+1)); [ \$n = 40 ] && input keyevent 3; done; p=\$(pidof $L); sleep $wait; kill -STOP \$p; (input keyevent 82 >/dev/null 2>&1 &); sleep 8; kill -CONT \$p"
    sleep 12; focus "tried $wait"
    if adb shell dumpsys window displays | grep -q "mCurrentFocus.*Not Responding" && ! adb shell cat /proc/"$(adb shell pidof $L)"/stat | grep -q ' T '; then adb logcat -d | grep -m1 "WindowManager: ANR in" | cut -c1-260; return 0; fi
  done
  return 1
}
for c in subscription.SubscriptionCheckoutHostTest lesson.PictureReviewDeckTest lesson.LearningLoopLeaseGuardTest onboarding.LiOnboardingChoicesTest; do
  provoke && echo "=== $c, dialog up, launcher alive" || { echo "=== $c, NO DIALOG: proves nothing"; status=1; continue; }
  adb logcat -c
  ./gradlew --no-daemon connectedDirectDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class=com.pomp.hskai.feature.$c && echo "=== RESULT $c passed" || { status=1; echo "=== RESULT $c FAILED"; }
  focus after; adb logcat -d -s SheetProbe:* | cut -c1-260 | head -170
done
exit $status
