import csv, html, json, os, re, sys
R = sys.argv[1]
def md2html(md):
    out, lines, i = [], md.split("\n"), 0
    def inline(t):
        t = html.escape(t)
        t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
        t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', t)
        return t
    while i < len(lines):
        l = lines[i]
        if l.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[-| :]+\|$", lines[i + 1].strip()):
            hdr = [c.strip() for c in l.strip().strip("|").split("|")]
            out.append("<table><tr>" + "".join(f"<th>{inline(c)}</th>" for c in hdr) + "</tr>")
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cells) + "</tr>"); i += 1
            out.append("</table>"); continue
        if l.startswith("```"):
            j = i + 1; buf = []
            while j < len(lines) and not lines[j].startswith("```"): buf.append(lines[j]); j += 1
            out.append("<pre>" + html.escape("\n".join(buf)) + "</pre>"); i = j + 1; continue
        m = re.match(r"^(#{1,4}) (.*)", l)
        if m: out.append(f"<h{len(m.group(1))+1}>{inline(m.group(2))}</h{len(m.group(1))+1}>")
        elif re.match(r"^\s*([-*]|\d+\.) ", l): out.append("<li>" + inline(re.sub(r"^\s*([-*]|\d+\.) ", "", l)) + "</li>")
        elif l.startswith(">"): out.append("<blockquote>" + inline(l[1:].strip()) + "</blockquote>")
        elif l.strip(): out.append("<p>" + inline(l) + "</p>")
        i += 1
    return "\n".join(out)
docs = ["README.md","ROADMAP.md","HANDOFF_PROMPT.md","MASTER_RESEARCH.md","DUOLINGO_MECHANISMS.md","LEARNING_ALGORITHMS.md","TRIGGER_AND_STATE_MATRIX.md","SCREEN_CATALOG.md","ANIMATION_CATALOG.md","CHARACTER_EMOTIONS.md","HSK_AI_GAP_ANALYSIS.md","IMPLEMENTATION_REQUIREMENTS.md","OPEN_QUESTIONS.md","QUESTS_RESEARCH.md","LESSON_FORMATS_DESIGN.md","VERIFICATION_LOG.md","WIDGET_ICON_NEW_FINDINGS.md","RESEARCH_LOG.md"]
sections = []
for d in docs:
    p = os.path.join(R, d)
    if os.path.exists(p):
        sections.append((d, md2html(open(p, encoding="utf-8").read())))
# screen notes from SCREEN_CATALOG rows
notes = {}
for line in open(os.path.join(R, "SCREEN_CATALOG.md"), encoding="utf-8"):
    m = re.match(r"^\| (K\d+[a-z]?)(?:–K\d+)? \| ([^|]+) \|", line)
    if m: notes[m.group(1)] = m.group(2).strip()
caps = list(csv.DictReader(open(os.path.join(R, "catalogs/captures.csv"), encoding="utf-8")))
shots = []
for c in caps:
    sid = c["id"]; base = re.match(r"^(K\d+|H\d+)", sid)
    title = notes.get(base.group(1) if base else sid, "")
    if os.path.exists(os.path.join(R, "Screenshots", sid + ".png")):
        shots.append({"id": sid, "time": c["device_time"], "act": c["activity"].split("/")[-1], "note": c["note"], "title": title})
events = [r["event"] for r in csv.DictReader(open(os.path.join(R, "catalogs/tracking_events.csv")))]
enums = json.load(open(os.path.join(R, "catalogs/enums.json")))
enum_rows = [{"c": e["class"].split(".")[-1], "k": " ".join(e["constants"])[:400]} for e in enums]
nav = "".join(f'<a href="#d{i}">{html.escape(n)}</a>' for i, (n, _) in enumerate(sections))
body = "".join(f'<section id="d{i}" class="doc"><h1>{html.escape(n)}</h1>{h}</section>' for i, (n, h) in enumerate(sections))
page = f"""<!DOCTYPE html><html lang="uz"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Duolingo 6.109.5 → HSK AI tadqiqoti</title><style>
body{{font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;margin:0;color:#1d2330;background:#f6f7f9}}
header{{position:sticky;top:0;background:#fff;border-bottom:1px solid #e3e6ea;padding:10px 16px;z-index:2}}
header nav a{{margin-right:10px;font-size:13px;color:#2563eb;text-decoration:none}}
main{{max-width:1200px;margin:0 auto;padding:16px}} h1{{font-size:22px}} h2{{font-size:18px;margin-top:28px}}
table{{border-collapse:collapse;width:100%;margin:10px 0;background:#fff;font-size:13px}} td,th{{border:1px solid #e3e6ea;padding:6px;vertical-align:top;text-align:left}}
th{{background:#f0f2f5}} code{{background:#eef1f5;padding:1px 4px;border-radius:4px;font-size:12px}} pre{{background:#0f172a;color:#e2e8f0;padding:10px;border-radius:8px;overflow:auto}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:12px}} .card{{background:#fff;border:1px solid #e3e6ea;border-radius:10px;padding:8px;font-size:12px}}
.card img{{width:100%;border-radius:6px;cursor:zoom-in}} .card b{{font-size:13px}} input,select{{padding:8px;border:1px solid #cdd3da;border-radius:8px;font-size:14px;margin:4px 6px 8px 0}}
.doc{{background:#fff;border:1px solid #e3e6ea;border-radius:12px;padding:8px 20px;margin:18px 0}} #lb{{position:fixed;inset:0;background:rgba(0,0,0,.8);display:none;align-items:center;justify-content:center;z-index:9}} #lb img{{max-height:95vh}}
.pill{{display:inline-block;background:#eef1f5;border-radius:12px;padding:2px 8px;margin:2px;font-size:12px}}
</style></head><body><header><b>Duolingo 6.109.5 → HSK AI</b> · <nav><a href="#screens">Ekranlar</a><a href="#events">Hodisalar</a><a href="#enums">Enumlar</a>{nav}</nav></header><main>
<p>Lokal tadqiqot hisoboti. Duolingo materiallari faqat tadqiqot uchun; ochiq repoga qo'yilmaydi. Belgilar: [KOD] kod, [RES] resurs, [KUZ] kuzatuv, [VID] vidjet agenti, [EHT] ehtimoliy, [SERVER?] server.</p>
<section id="screens"><h1>Ekranlar ({len(shots)})</h1><input id="q" placeholder="Qidirish: ID, matn, activity…" oninput="flt()"><select id="kind" onchange="flt()"><option value="">Hammasi</option><option value="K">Duolingo (K)</option><option value="H">HSK AI (H)</option></select>
<div class="grid" id="grid"></div></section>
<section id="events"><h1>Analitika hodisalari ({len(events)})</h1><input id="qe" placeholder="Qidirish: streak, combo, quest…" oninput="fe()"><div id="ev"></div></section>
<section id="enums"><h1>Enumlar ({len(enum_rows)})</h1><input id="qn" placeholder="Qidirish: Streak, Combo, Widget…" oninput="fn()"><table id="en"></table></section>
{body}</main><div id="lb" onclick="this.style.display='none'"><img id="lbi"></div>
<script>
const S={json.dumps(shots, ensure_ascii=False)};const E={json.dumps(events)};const N={json.dumps(enum_rows, ensure_ascii=False)};
function esc(s){{return String(s).replace(/[&<>]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;'}}[c]))}}
function flt(){{const q=document.getElementById('q').value.toLowerCase(),k=document.getElementById('kind').value;document.getElementById('grid').innerHTML=S.filter(s=>(!k||s.id.startsWith(k))&&(s.id+s.note+s.title+s.act).toLowerCase().includes(q)).map(s=>`<div class="card"><img loading="lazy" src="Screenshots/${{s.id}}.png" onclick="lb('Screenshots/${{s.id}}.png')"><b>${{esc(s.id)}}</b><div>${{esc(s.title)}}</div><div style="color:#667">${{esc(s.note)}}</div><div style="color:#99a">${{esc(s.time)}} · ${{esc(s.act)}}</div></div>`).join('')}}
function fe(){{const q=document.getElementById('qe').value.toLowerCase();document.getElementById('ev').innerHTML=E.filter(e=>e.includes(q)).slice(0,600).map(e=>`<span class="pill">${{esc(e)}}</span>`).join('')}}
function fn(){{const q=document.getElementById('qn').value.toLowerCase();document.getElementById('en').innerHTML='<tr><th>Enum</th><th>Qiymatlar</th></tr>'+(q.length<2?'':N.filter(r=>(r.c+' '+r.k).toLowerCase().includes(q)).slice(0,300).map(r=>`<tr><td>${{esc(r.c)}}</td><td>${{esc(r.k)}}</td></tr>`).join(''))}}
function lb(s){{document.getElementById('lbi').src=s;document.getElementById('lb').style.display='flex'}}
flt();fe();fn();
</script></body></html>"""
open(os.path.join(R, "report.html"), "w", encoding="utf-8").write(page)
print("report.html", len(shots), "shots", len(sections), "docs")
