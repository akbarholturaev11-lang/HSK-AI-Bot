#!/bin/bash
# strokes for 空 (layout observed in K63/K70b), full character
ADB=~/Library/Android/sdk/platform-tools/adb; S(){ $ADB shell input swipe $1 $2 $3 $4 300; sleep 0.5; }
S 535 1005 535 1100; S 290 1135 252 1270
$ADB shell "input motionevent DOWN 300 1150; input motionevent MOVE 450 1135; input motionevent MOVE 650 1115; input motionevent MOVE 805 1105; input motionevent MOVE 790 1150; input motionevent MOVE 765 1185; input motionevent UP 765 1185"; sleep 0.5
S 445 1245 300 1400; S 615 1230 785 1372
[ "$1" = "full" ] && { S 335 1505 735 1480; S 530 1525 535 1690; S 215 1720 885 1690; }
true
