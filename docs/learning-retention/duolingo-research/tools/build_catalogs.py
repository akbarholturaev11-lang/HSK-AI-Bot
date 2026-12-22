"""Build searchable catalogs from the jadx output (research only, local)."""
import csv, json, os, re, sys
R = sys.argv[1]
SRC = os.path.join(R, "Evidence/jadx/src/sources")
RES = os.path.join(R, "Evidence/jadx/res/resources")
OUT = os.path.join(R, "catalogs")

# 1. Tracking events (obfuscated enum kvc0: field -> event name)
ev = []
p = os.path.join(SRC, "defpackage/kvc0.java")
for m in re.finditer(r'public static final kvc0 (\w+) = new kvc0\("([^"]+)"\)', open(p).read()):
    ev.append({"field": "kvc0." + m.group(1), "event": m.group(2)})
with open(os.path.join(OUT, "tracking_events.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["field", "event"]); w.writeheader(); w.writerows(ev)

# 2. Enums under com/duolingo (readable names)
enums = []
const_re = re.compile(r'^\s{4}([A-Z][A-Z0-9_]{1,})(\((?:[^;]{0,200})\))?[,;]\s*$', re.M)
new_re = re.compile(r'new \w+\("([A-Z][A-Z0-9_]+)", \d+')
for dp, dn, fn in os.walk(os.path.join(SRC, "com/duolingo")):
    for name in fn:
        if not name.endswith(".java"): continue
        path = os.path.join(dp, name)
        s = open(path, encoding="utf-8", errors="ignore").read()
        if " enum " not in s and "Enum<" not in s and "EnumEntries" not in s and "$VALUES" not in s: continue
        consts = []
        for m in const_re.finditer(s):
            c = m.group(1)
            if c not in consts and c not in ("CREATOR", "INSTANCE", "Companion"): consts.append(c)
        for m in new_re.finditer(s):
            if m.group(1) not in consts: consts.append(m.group(1))
        args = {m.group(1): (m.group(2) or "")[:160] for m in const_re.finditer(s)}
        if consts:
            rel = os.path.relpath(path, SRC)
            enums.append({"class": rel[:-5].replace("/", "."), "file": rel, "constants": consts, "args": args})
json.dump(enums, open(os.path.join(OUT, "enums.json"), "w"), indent=1, ensure_ascii=False)
with open(os.path.join(OUT, "enums.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["class", "constant", "args", "file"])
    for e in enums:
        for c in e["constants"]:
            w.writerow([e["class"], c, e["args"].get(c, ""), e["file"]])

# 3. Data-class fields -> CSV
dc = json.load(open(os.path.join(OUT, "dataclass_fields_raw.json")))
with open(os.path.join(OUT, "dataclass_fields.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["class", "fields", "file"])
    for k, (p2, fields) in sorted(dc.items()):
        w.writerow([k, ";".join(fields), p2])

# 4. Resource inventory: raw, assets, drawables
inv = []
for sub in ("res/raw", "assets"):
    base = os.path.join(RES, sub)
    for dp, dn, fn in os.walk(base):
        for name in fn:
            path = os.path.join(dp, name)
            ext = os.path.splitext(name)[1].lower()
            kind = {".json": "lottie_or_json", ".riv": "rive", ".mp3": "sound", ".ogg": "sound", ".wav": "sound",
                    ".m4a": "sound", ".lottie": "lottie", ".webp": "image", ".png": "image", ".mp4": "video"}.get(ext, ext or "none")
            inv.append({"area": sub, "path": os.path.relpath(path, RES), "kind": kind, "bytes": os.path.getsize(path)})
dr = 0
for dp, dn, fn in os.walk(os.path.join(RES, "res")):
    if "/drawable" not in dp: continue
    for name in fn:
        dr += 1
        inv.append({"area": os.path.basename(dp), "path": os.path.relpath(os.path.join(dp, name), RES),
                    "kind": "drawable", "bytes": os.path.getsize(os.path.join(dp, name))})
with open(os.path.join(OUT, "resources_inventory.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["area", "path", "kind", "bytes"]); w.writeheader(); w.writerows(inv)
print(len(ev), "events;", len(enums), "enums;", len(dc), "dataclasses;", len(inv), "resources (", dr, "drawables)")
