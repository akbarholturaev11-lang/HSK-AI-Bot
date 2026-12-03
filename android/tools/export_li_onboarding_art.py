#!/usr/bin/env python3
"""Bundle the original live PWA Li poses, without redrawing or generating art.

Uses the existing Playwright development environment, like export_checkout_panda.
The source is read only; open-eye/static poses are the reduced-motion baseline.
"""
from pathlib import Path
import hashlib
import json
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]


def export() -> None:
    source = (ROOT / "app/static/course_v3_li_onboarding.html").read_text()
    panda = source[source.index("function panda(pose)"):source.index("/* Where the halo sits")]
    flame = source[source.index("function flame()"):source.index("function books()")]
    out = ROOT / "android/app/src/main/res/drawable-nodpi"
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 150, "height": 164}, device_scale_factor=3)
        page.set_content("""<style>html,body{margin:0;background:transparent}
          #art{width:150px;height:164px}svg{display:block;width:100%;height:100%}
          .pd-smile,.pd-blink{display:none}</style><div id="art"></div>""")
        for pose in ("think", "wave", "point", "read", "write", "cheer", "hug"):
            svg = page.evaluate("pose=>{" + panda + ";return panda(pose)}", pose)
            page.locator("#art").evaluate("(el,svg)=>el.innerHTML=svg", svg)
            page.locator("#art").screenshot(path=str(out / f"li_panda_{pose}.png"), omit_background=True)
        svg = page.evaluate("()=>{" + flame + ";return flame()}")
        page.locator("#art").evaluate("(el,svg)=>{el.style.height='150px';el.innerHTML=svg}", svg)
        page.locator("#art").screenshot(path=str(out / "li_streak_flame.png"), omit_background=True)
        browser.close()
    manifest = {
        "source": "app/static/course_v3_li_onboarding.html",
        "renderer_sha256": hashlib.sha256((panda + flame).encode()).hexdigest(),
        "images": {str(file.relative_to(ROOT)): hashlib.sha256(file.read_bytes()).hexdigest()
                   for file in sorted(out.glob("li_*.png"))},
    }
    (ROOT / "android/tools/li_onboarding_art.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    export()
