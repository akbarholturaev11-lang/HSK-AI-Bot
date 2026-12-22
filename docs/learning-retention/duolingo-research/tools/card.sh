#!/bin/bash
# tools/card.sh <ID>  -> capture + short summary of the current card
R="$(cd "$(dirname "$0")/.." && pwd)"
"$R/tools/cap.sh" "$1" "${2:-}" >/dev/null
python3 -I "$R/tools/ui.py" "$R/Evidence/ui-dumps/$1.xml" | grep -E "challengeInstruction|optionText|choiceToken|hintablePrompt|prompt|character |scaledText|Осталось|text=' |text='[А-ЯЁ]{4,}|desc='[^']{1,30}'" | grep -vE "Пожаловаться|settingsButton" | sed -E 's/ clk=. sel=. / /;s/\[[0-9,]+\] //' | cut -c1-120
