#!/usr/bin/env bash
# Temporary: removed before the pull request.
adb logcat -G 16M; adb logcat -c; status=0
for i in 1 2; do
  ./gradlew --no-daemon connectedDirectDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class="$1" || status=$?
  echo "=== PROBE $i"; adb logcat -d -s SheetProbe:* | cut -c1-3200; adb logcat -c
done
exit $status
