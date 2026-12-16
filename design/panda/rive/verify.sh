#!/usr/bin/env bash
set -euo pipefail

# An installed/pinned Rive CLI or an absolute local path is all this needs.
# The proof deliberately does not log in, export or upload to Rive.
project="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
rive="${RIVE_CLI:-rive}"
out="$(mktemp -d "${TMPDIR:-/tmp}/hsk-panda-verify.XXXXXX")"
mkdir "$out/home" "$out/project"
cp "$project/scene.rml" "$project/rive.yaml" "$out/project/"
project="$out/project"
export HOME="$out/home" XDG_CONFIG_HOME="$out/home"
"$rive" analytics off >/dev/null
"$rive" --version
"$rive" "$project" --verify --json >"$out/verify.json"
"$rive" inspect "$project" --json >"$out/inspect.json"

cd "$out"
cat > commands.txt <<'COMMANDS'
advance 2
screenshot 01-idle.png
data correct=1
advance 13
screenshot 02-correct.png
advance 65
screenshot 03-recovered.png
data wrong=1
advance 18
screenshot 04-wrong.png
advance 70
data streak=1
advance 18
screenshot 05-streak.png
advance 70
data complete=1
advance 23
screenshot 06-complete.png
advance 100
data hint=1
advance 19
screenshot 07-hint.png
advance 90
data viseme=1
advance 4
screenshot 08-open.png
data viseme=2
advance 4
screenshot 09-wide.png
data viseme=3
advance 4
screenshot 10-rounded.png
data viseme=0
advance 4
screenshot 11-close.png
quit
COMMANDS
"$rive" "$project" --commands=commands.txt >engine.log 2>&1
# Same engine, time and number of VM operations with neutral values. This
# catches a disconnected trigger even if the regular idle is animated.
sed -e 's/^data .*/data viseme=0/' -e 's/^screenshot /screenshot control-/' commands.txt > control.txt
"$rive" "$project" --commands=control.txt >control.log 2>&1
python3 - <<'PY'
from hashlib import sha256
import json
from pathlib import Path
import struct

verification = json.loads(Path("verify.json").read_text())
assert verification["success"] and not verification["errors"] and not verification["warnings"], verification
problems = json.loads(Path("inspect.json").read_text())["problems"]
assert not problems, problems
responses = Path("engine.log").read_text().splitlines()
assert not any(line.startswith("err ") for line in responses), "\n".join(responses)
assert responses.count("ok data") == 9, "\n".join(responses)
assert sum(line.startswith("ok screenshot: ") for line in responses) == 11
captures = sorted(Path(".").glob("[0-9]*.png"))
assert len(captures) == 11
for frame in captures:
    data = frame.read_bytes()
    assert data[:8] == bytes.fromhex("89504e470d0a1a0a") and struct.unpack(">II", data[16:24]) == (124, 130), frame
assert len({sha256(frame.read_bytes()).hexdigest() for frame in captures}) == 11
for n in (2, 4, 5, 6, 7, 8, 9, 10):
    frame = captures[n - 1]
    assert frame.read_bytes() != frame.with_name(f"control-{frame.name}").read_bytes(), f"{frame}: same as idle control"
print("Rive accepts 9 updates; all 8 active poses differ from a neutral control; 11 distinct PNGs at 124x130; inspect clean.")
PY
printf 'Frame proofs and diagnostics: %s\n' "$out"
