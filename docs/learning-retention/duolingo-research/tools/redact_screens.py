"""Blur personal names in screenshots using the uiautomator bounds. Usage: redact_screens.py <src_dir> <dump_dir> <out_dir>"""
import re, sys, pathlib, xml.etree.ElementTree as ET
from PIL import Image, ImageFilter
NAMES = re.compile(r"Akbarshoh|randy|陪你单身|长相思|Bill Kim|一缕轻烟|小小")
src, dumps, out = map(pathlib.Path, sys.argv[1:4]); out.mkdir(parents=True, exist_ok=True)
done = []
for png in sorted(src.glob("*.png")):
    d = dumps / (png.stem + ".xml")
    im = Image.open(png).convert("RGB"); hit = 0
    if d.exists():
        try: tree = ET.parse(d)
        except Exception: tree = None
        if tree is not None:
            for n in tree.iter("node"):
                if NAMES.search((n.get("text") or "") + " " + (n.get("content-desc") or "")):
                    b = list(map(int, re.findall(r"\d+", n.get("bounds") or "")))
                    if len(b) != 4: continue
                    x1, y1, x2, y2 = max(0, b[0] - 6), max(0, b[1] - 6), min(im.width, b[2] + 6), min(im.height, b[3] + 6)
                    patch = im.crop((x1, y1, x2, y2)).filter(ImageFilter.GaussianBlur(28))
                    im.paste(patch, (x1, y1)); hit += 1
    im.save(out / png.name, optimize=True)
    if hit: done.append((png.stem, hit))
print("redacted:", done)
