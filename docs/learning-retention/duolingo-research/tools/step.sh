#!/bin/bash
# tap (x,y) then capture: tools/step.sh <x> <y> <ID> <note> [wait]
ADB=~/Library/Android/sdk/platform-tools/adb; R="$(cd "$(dirname "$0")/.." && pwd)"
$ADB shell input tap "$1" "$2"; sleep "${5:-2.5}"
"$R/tools/cap.sh" "$3" "$4" >/dev/null
python3 -I "$R/tools/ui.py" "$R/Evidence/ui-dumps/$3.xml" | grep -vE "settingsButton|countNumber|Пожаловаться" | cut -c1-170
