#!/usr/bin/env bash
# Preserve the test result and capture the synthetic inbox screens on failure too.
set -euo pipefail

distribution="${1:?distribution is required}"
shift
case "$distribution" in direct|play) ;; *) exit 64 ;; esac
if [[ $# -eq 0 ]]; then exit 64; fi

source_dir=/sdcard/Android/data/com.pomp.hskai.qa/files/inbox-qa
destination="app/build/reports/androidTests/inbox-$distribution"
mkdir -p "$destination"
# Gradle uninstalls the QA APK and removes its private external directory
# before it returns. Pull once the test has atomically published its last PNG.
capture_when_ready() {
    until adb shell test -f "$source_dir/$distribution-tg-dark-large-error.png"; do
        sleep 1
    done
    adb pull "$source_dir/." "$destination/"
}
capture_when_ready &
collector=$!
trap 'kill "$collector" 2>/dev/null || true' EXIT
test_status=0
"$@" || test_status=$?
capture_status=0
if kill -0 "$collector" 2>/dev/null; then
    kill "$collector" 2>/dev/null || true
    wait "$collector" 2>/dev/null || true
    # Keep any available evidence even if the device tests stopped early.
    adb pull "$source_dir/." "$destination/" || capture_status=$?
else
    wait "$collector" || capture_status=$?
fi
trap - EXIT
if [[ $test_status -ne 0 ]]; then exit "$test_status"; fi
exit "$capture_status"
