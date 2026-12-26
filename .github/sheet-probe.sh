#!/usr/bin/env bash
# Temporary: removed before the pull request.
L=com.google.android.apps.nexuslauncher; status=0
focus() { adb shell dumpsys window displays | grep -m1 mCurrentFocus | sed 's/^ */  '"$1"': /'; }
if [ "$COPY" -le 3 ]; then echo "=== WITH THE FIX, the launcher recovers after its dialog"; else echo "=== WITH THE FIX, the launcher stays frozen"; fi
adb logcat -G 16M
./gradlew --no-daemon assembleDirectDebug assembleDirectDebugAndroidTest || exit 1
adb root; sleep 3; adb wait-for-device
for c in subscription.SubscriptionCheckoutHostTest lesson.PictureReviewDeckTest lesson.LearningLoopLeaseGuardTest onboarding.LiOnboardingChoicesTest; do
  # A launcher that cannot answer: the same dialog a slow boot shows.
  adb shell input keyevent KEYCODE_HOME; sleep 4; adb shell kill -STOP "$(adb shell pidof $L)"
  for i in $(seq 1 12); do adb shell input tap 500 1200 & sleep 5; adb shell dumpsys window displays | grep -q "mCurrentFocus.*Not Responding" && break; done
  if [ "$COPY" -le 3 ]; then adb shell kill -CONT "$(adb shell pidof $L)"; sleep 5; fi
  echo "=== $c"; focus before; adb logcat -c
  ./gradlew --no-daemon connectedDirectDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class=com.pomp.hskai.feature.$c && echo "=== RESULT $c passed" || { status=1; echo "=== RESULT $c FAILED"; }
  focus after; adb logcat -d -s SheetProbe:* | cut -c1-260 | head -170; adb shell am force-stop $L; sleep 2
done
exit $status
