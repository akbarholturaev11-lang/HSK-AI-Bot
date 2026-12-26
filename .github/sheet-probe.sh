#!/usr/bin/env bash
# Temporary: removed before the pull request.
adb logcat -G 16M; adb logcat -c; status=0
# Copies 4-6 run on a busy machine: the failure looks like a race.
if [ "${BUSY:-0}" -ge 4 ]; then for n in 1 2 3; do (while :; do :; done) & done; trap "kill $(jobs -p | tr "\n" " ")" EXIT; fi
for i in 1 2 3; do
  ./gradlew --no-daemon connectedDirectDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class="$1" || status=$?
  echo "=== PROBE $i"; adb logcat -d -s SheetProbe:* | cut -c1-3200; adb logcat -c
done
exit $status
