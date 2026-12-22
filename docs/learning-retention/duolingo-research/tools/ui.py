"""Print clickable/text nodes with centers from a uiautomator dump: python3 tools/ui.py <xml>"""
import re, sys, xml.etree.ElementTree as ET
t = ET.parse(sys.argv[1])
for n in t.iter("node"):
    tx = n.get("text") or ""; cd = n.get("content-desc") or ""; rid = (n.get("resource-id") or "").split("/")[-1]
    b = re.findall(r"\d+", n.get("bounds") or "")
    if not b: continue
    x1, y1, x2, y2 = map(int, b); cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    if tx or cd or (n.get("clickable") == "true" and rid):
        print(f"{cx:4d},{cy:4d} [{x1},{y1},{x2},{y2}] clk={n.get('clickable')[0]} sel={n.get('selected')[0]} id={rid} text={tx!r} desc={cd!r}")
