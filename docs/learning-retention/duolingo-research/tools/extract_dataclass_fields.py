import os, re, sys, json
root = sys.argv[1]; out = sys.argv[2]
pat = re.compile(r'"([A-Z][A-Za-z0-9]+)\(([a-z][A-Za-z0-9]*)="')
field = re.compile(r'", ([a-z][A-Za-z0-9]*)="|"([a-z][A-Za-z0-9]*)="')
res = {}
for dp, dn, fn in os.walk(root):
    for f in fn:
        if not f.endswith('.java'): continue
        p = os.path.join(dp, f)
        try: s = open(p, encoding='utf-8', errors='ignore').read()
        except Exception: continue
        for m in pat.finditer(s):
            cls = m.group(1)
            # collect subsequent field names in the same toString chain (next ~1500 chars)
            seg = s[m.start(): m.start()+2500]
            fields = [m.group(2)] + [a or b for a, b in re.findall(r'"(?:, )?([a-z][A-Za-z0-9]*)=|", ([a-z][A-Za-z0-9]*)="', seg)]
            seen = []
            for x in fields:
                if x and x not in seen: seen.append(x)
            res.setdefault(cls, (os.path.relpath(p, root), seen[:40]))
json.dump(res, open(out, 'w'), indent=0)
print(len(res))
