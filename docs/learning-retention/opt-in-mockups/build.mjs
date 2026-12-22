// node build.mjs  -> maket.html (one self-contained page)
import { readFileSync as rd, writeFileSync as wr } from "node:fs"; import { scenes } from "./scenes.mjs"; import { H as P } from "./kit.mjs";
process.chdir(new URL(".", import.meta.url).pathname);
const uri = s => "data:image/svg+xml," + encodeURIComponent(s), img = f => "data:image/jpeg;base64," + rd(f).toString("base64");
const SC = Object.fromEntries(Object.entries(scenes).map(([k, v]) => [k, uri(v)]));
const PANDA = Object.fromEntries(["wave", "point"].map(k => [k, P.pandaWardrobe("guide", k).replace(/ class="[^"]*"/g, "")]));
const COURSE = Object.fromEntries(["uz", "ru", "tj"].map(l => [l, Object.fromEntries([390, 320, 430].map(w => [w, img(`c_${l}_${w}.jpg`)]))]));
const data = `const SCENES=${JSON.stringify(SC)},PANDA=${JSON.stringify(PANDA)},COURSE=${JSON.stringify(COURSE)},LOGO=${JSON.stringify(img("logo_s.jpg"))};`;
wr("maket.html", `<!DOCTYPE html><html lang="uz"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Maket: eslatma va vidjet</title><style>${rd("ui.css", "utf8")}${rd("page.css", "utf8")}</style></head><body><div id="app"></div><script>${data}${rd("ui.js", "utf8")}${rd("page.js", "utf8")}</script></body></html>`);
