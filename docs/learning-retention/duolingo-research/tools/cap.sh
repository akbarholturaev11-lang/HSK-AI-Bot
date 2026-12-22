#!/bin/bash
# Usage: tools/cap.sh <ID> [note]  -> Screenshots/<ID>.png + Evidence/ui-dumps/<ID>.xml + row in catalogs/captures.csv
ADB=~/Library/Android/sdk/platform-tools/adb
R="$(cd "$(dirname "$0")/.." && pwd)"
ID="$1"; NOTE="${2:-}"
TS=$($ADB shell date +%Y-%m-%dT%H:%M:%S%z | tr -d '\r')
$ADB exec-out screencap -p > "$R/Screenshots/$ID.png"
$ADB shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1 && $ADB pull /sdcard/ui.xml "$R/Evidence/ui-dumps/$ID.xml" >/dev/null 2>&1
ACT=$($ADB shell dumpsys activity activities 2>/dev/null | grep -m1 -E "topResumedActivity|mResumedActivity" | sed -E 's/.*\{[^ ]+ [^ ]+ ([^ ]+).*/\1/' | tr -d '\r')
[ -f "$R/catalogs/captures.csv" ] || echo "id,device_time,activity,note" > "$R/catalogs/captures.csv"
echo "\"$ID\",\"$TS\",\"$ACT\",\"$NOTE\"" >> "$R/catalogs/captures.csv"
echo "$ID $TS $ACT"
