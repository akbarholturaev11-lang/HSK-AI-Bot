#!/usr/bin/env bash
# Temporary: removed before the pull request.
adb logcat -G 16M; status=0
echo "=== BOOT"; adb shell dumpsys window displays | grep -E "mCurrentFocus|mFocusedApp"; adb logcat -d | grep -E "ANR in|Application Not Responding" | head -5
for i in 1 2; do
  adb logcat -c
  ./gradlew --no-daemon connectedDirectDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class="$1" || status=$?
  echo "=== PROBE $i"; adb logcat -d -s SheetProbe:* | cut -c1-600; adb logcat -d | grep -E "ANR in|Application Not Responding" | head -5
  adb logcat -d -s TestRunner:* | grep -E "started: " | grep -B3 supportSheetReturns
done
exit $status
