#!/usr/bin/env bash
# Temporary: removed before the pull request.
adb logcat -G 16M; adb logcat -c
./gradlew --no-daemon connectedDirectDebugAndroidTest -Pandroid.testInstrumentationRunnerArguments.class="$1"; status=$?
echo "=== PROBE"; adb logcat -d -s SheetProbe:* | cut -c1-3200
exit $status
