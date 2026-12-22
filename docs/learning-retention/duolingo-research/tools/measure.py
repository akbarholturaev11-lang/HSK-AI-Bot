"""Measure Duolingo reference frames: px -> dp (420 dpi => 2.625 px/dp) and sampled colours."""
import json, sys
from PIL import Image
PXDP = 2.625
def hexc(p): return "#%02X%02X%02X" % p[:3]
def dp(v): return round(v / PXDP, 1)
def runs(img, y, x0=0, x1=None, tol=10):
    x1 = x1 or img.width; out = []; cur = None; start = x0
    for x in range(x0, x1):
        p = img.getpixel((x, y))[:3]
        if cur is None: cur = p; start = x; continue
        if max(abs(a - b) for a, b in zip(p, cur)) > tol:
            out.append((start, x - 1, cur)); cur = p; start = x
    out.append((start, x1 - 1, cur)); return [r for r in out if r[1] - r[0] >= 6]
def vruns(img, x, y0=0, y1=None, tol=10):
    y1 = y1 or img.height; out = []; cur = None; start = y0
    for y in range(y0, y1):
        p = img.getpixel((x, y))[:3]
        if cur is None: cur = p; start = y; continue
        if max(abs(a - b) for a, b in zip(p, cur)) > tol:
            out.append((start, y - 1, cur)); cur = p; start = y
    out.append((start, y1 - 1, cur)); return [r for r in out if r[1] - r[0] >= 6]
res = {}
for name in sys.argv[1:]:
    im = Image.open(f"Screenshots/{name}.png").convert("RGB")
    d = {"size_px": im.size}
    # progress bar row (y=216): fill / track
    r = runs(im, 216, 150, 870)
    d["progress_row_y216"] = [{"x_dp": [dp(a), dp(b)], "color": hexc(c)} for a, b, c in r][:4]
    # bottom area column x=60: feedback panel
    v = vruns(im, 60, 1900, 2400)
    d["bottom_col_x60"] = [{"y_dp": [dp(a), dp(b)], "color": hexc(c)} for a, b, c in v][:6]
    # button column x=540 near bottom
    v2 = vruns(im, 540, 2100, 2330)
    d["button_col_x540"] = [{"y_dp": [dp(a), dp(b)], "color": hexc(c)} for a, b, c in v2][:6]
    res[name] = d
json.dump(res, open("catalogs/measurements.json", "w"), indent=1)
for k, d in res.items():
    print("==", k)
    for key in ("progress_row_y216", "bottom_col_x60", "button_col_x540"): print(key, d[key])
