#!/usr/bin/env bash
# Preserve the test result and capture the synthetic inbox screens on failure too.
set -euo pipefail

distribution="${1:?distribution is required}"
shift
case "$distribution" in direct|play) ;; *) exit 64 ;; esac
if [[ $# -eq 0 ]]; then exit 64; fi

capture_host_diagnostics() {
    local destination="$1"
    # Synthetic CI host/device state only: no environment dump, app logcat,
    # learner content or provider credentials. This must not replace a failure.
    {
        printf 'Host kernel\n'
        uname -sr
        printf '\nHost filesystem space\n'
        df -h "$destination" || true
        if [[ -f /proc/meminfo ]]; then
            printf '\nHost memory\n'
            awk '/^(MemTotal|MemAvailable|SwapTotal|SwapFree):/' /proc/meminfo
            printf '\nEmulator process memory\n'
            ps -eo pid,stat,rss,vsz,comm | awk 'NR==1 || /qemu|emulator/'
            printf '\nKernel emulator/OOM diagnostics\n'
            sudo -n dmesg --color=never 2>/dev/null | grep -Ei 'qemu|emulator|out of memory|oom-kill|killed process|segfault' | tail -40 || true
            if command -v coredumpctl >/dev/null 2>&1; then
                printf '\nEmulator crash index\n'
                timeout 5s coredumpctl list --no-pager --no-legend 2>/dev/null | grep -Ei 'qemu|emulator' | tail -10 || true
            fi
        fi
        printf '\nADB devices\n'
        timeout 5s adb devices -l || true
        printf '\nADB state\n'
        timeout 5s adb get-state || true
        printf '\nADB window focus\n'
        timeout 5s adb shell dumpsys window displays | grep -E '^[[:space:]]*m(CurrentFocus|FocusedApp|TopFocusedDisplayId)=' | head -10 || true
        printf '\nADB power state\n'
        timeout 5s adb shell dumpsys power | grep -E '^[[:space:]]*m(Wakefulness|IsPowered|PlugType|StayOn|ScreenOffTimeoutSetting)=' | head -10 || true
    } > "$destination/host-diagnostics.txt" 2>&1 || true
}

capture_reports() {
    local test_status=$?
    trap - EXIT
    local capture_status=0
    local destination="app/build/reports/androidTests/inbox-$distribution"
    mkdir -p "$destination" || capture_status=$?
    if [[ $capture_status -eq 0 ]]; then
        adb pull "/sdcard/Pictures/hsk-inbox-qa/$distribution/." "$destination/" || capture_status=$?
        # Connected tests can finish successfully while ADB loses its transport.
        # Recover only that observed offline state. Required images and the
        # original Gradle result remain authoritative.
        if [[ $capture_status -ne 0 ]] &&
                [[ "$(timeout 5s adb get-state 2>&1)" == *"device offline"* ]]; then
            if timeout 5s adb reconnect offline && timeout 20s adb wait-for-device; then
                capture_status=0
                adb pull "/sdcard/Pictures/hsk-inbox-qa/$distribution/." "$destination/" || capture_status=$?
            fi
        fi
    fi
    if [[ $test_status -ne 0 || $capture_status -ne 0 ]]; then
        capture_host_diagnostics "$destination" || true
    fi
    if [[ $test_status -ne 0 ]]; then exit "$test_status"; fi
    exit "$capture_status"
}
trap capture_reports EXIT
"$@"
