import sys, pathlib
from playwright.sync_api import sync_playwright
R = pathlib.Path(sys.argv[1]); out = R / "Prototypes"; out.mkdir(exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1500, "height": 1000}, device_scale_factor=2)
    pg.goto((R / "Prototypes/lesson-formats.html").as_uri()); pg.wait_for_timeout(1500)
    for el in pg.query_selector_all(".f[data-k]"):
        k = el.get_attribute("data-k")
        pg.evaluate("(k)=>{const f=document.querySelector(`.f[data-k=${k}]`);f.parentElement.dataset.o=1}", k)
        el.evaluate("e=>{e.style.transform='none';e.parentElement.style.width='390px';e.parentElement.style.height='844px'}")
        el.screenshot(path=str(out / f"HSKAI-{k}.png"))
        el.evaluate("e=>{e.style.transform='';e.parentElement.style.width='';e.parentElement.style.height=''}")
    pg.screenshot(path=str(out / "gallery-top.png"), full_page=False)
    b.close()
print(sorted(x.name for x in out.glob("HSKAI-*.png")))
