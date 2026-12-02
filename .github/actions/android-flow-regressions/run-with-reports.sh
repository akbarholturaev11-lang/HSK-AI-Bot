#!/usr/bin/env bash
# Preserve the test result and capture the synthetic inbox screens on failure too.
set -euo pipefail

distribution="${1:?distribution is required}"
shift
case "$distribution" in direct|play) ;; *) exit 64 ;; esac
if [[ $# -eq 0 ]]; then exit 64; fi

capture_reports() {
    local test_status=$?
    trap - EXIT
    local capture_status=0
    local destination="app/build/reports/androidTests/inbox-$distribution"
    mkdir -p "$destination" || capture_status=$?
    if [[ $capture_status -eq 0 ]]; then
        adb pull /sdcard/Android/data/com.pomp.hskai.qa/files/inbox-qa/. "$destination/" || capture_status=$?
    fi
    if [[ $test_status -ne 0 ]]; then exit "$test_status"; fi
    exit "$capture_status"
}
trap capture_reports EXIT
"$@"
