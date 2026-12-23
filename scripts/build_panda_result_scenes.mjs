// The result scenes for Android, sampled from the web's own functions
// (app/static/assets/characters/hsk-panda-results.js). One Panda everywhere and
// no scene drawn by hand twice: change a scene there, then run this.
//
//   node scripts/build_panda_result_scenes.mjs          # write
//   node scripts/build_panda_result_scenes.mjs --check  # CI: fail on drift
//
// A file holds what PandaReel.kt replays: `structs` (the shapes of a frame, in
// drawing order), and `runs` (consecutive frames with the same shapes). Every
// number of a shape is one integer when it never changes in the run, else the
// first value followed by differences. Android blends between two frames of a
// run and never across runs, so a thing that jumps starts a new run.
import { mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const repo = new URL("../", import.meta.url);
const out = new URL("android/app/src/main/assets/panda-results/", repo);
const context = vm.createContext({ window: {} });
for (const file of ["hsk-panda-scenes.js", "hsk-panda-results.js"]) {
  vm.runInContext(readFileSync(new URL("app/static/assets/characters/" + file, repo), "utf8"), context);
}
const R = context.window.HSKPandaResults;

export const FPS = 24;
const FRAMES = Math.round(R.seconds * FPS) + 1;
const UNIT = 100, TURN = 10000; // coordinates in hundredths, matrix turns in ten-thousandths
const JUMP = 45; // units a shape may move in one frame before it counts as a jump

const NUMBER = /[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?/gi;
const times = (a, b) => [
  a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
  a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5],
];
function transform(text) {
  let m = [1, 0, 0, 1, 0, 0];
  for (const [, name, body] of text.matchAll(/(\w+)\(([^)]*)\)/g)) {
    const v = body.match(NUMBER).map(Number);
    if (name === "translate") m = times(m, [1, 0, 0, 1, v[0], v[1] || 0]);
    else if (name === "scale") m = times(m, [v[0], 0, 0, v[1] ?? v[0], 0, 0]);
    else if (name === "rotate") {
      const r = v[0] * Math.PI / 180, c = Math.cos(r), s = Math.sin(r), [x, y] = [v[1] || 0, v[2] || 0];
      m = times(m, [c, s, -s, c, x - c * x + s * y, y - s * x - c * y]);
    } else throw new Error("Unknown transform " + name);
  }
  return m;
}
/** Any path as absolute M L Q C Z. */
function outline(d) {
  let x = 0, y = 0, sx = 0, sy = 0, qx = 0, qy = 0, kinds = "";
  const points = [], add = (kind, ...v) => { kinds += kind; points.push(...v); };
  for (const [, command, body] of d.matchAll(/([a-zA-Z])([^a-zA-Z]*(?:e[-+]?\d[^a-zA-Z]*)*)/g)) {
    const low = command.toLowerCase(), rel = command === low, v = (body.match(NUMBER) || []).map(Number);
    const size = { m: 2, l: 2, h: 1, v: 1, q: 4, t: 2, c: 6, z: 0 }[low];
    if (size === undefined) throw new Error("Unknown path command " + command);
    if (low === "z") { add("Z"); x = sx; y = sy; qx = x; qy = y; continue; }
    for (let i = 0; i < v.length; i += size) {
      const p = v.slice(i, i + size), ox = rel ? x : 0, oy = rel ? y : 0;
      if (low === "m" || low === "l") { x = p[0] + ox; y = p[1] + oy; const first = low === "m" && i === 0; add(first ? "M" : "L", x, y); if (first) { sx = x; sy = y; } qx = x; qy = y; }
      else if (low === "h") { x = p[0] + ox; add("L", x, y); qx = x; qy = y; }
      else if (low === "v") { y = p[0] + oy; add("L", x, y); qx = x; qy = y; }
      else if (low === "q") { qx = p[0] + ox; qy = p[1] + oy; x = p[2] + ox; y = p[3] + oy; add("Q", qx, qy, x, y); }
      else if (low === "t") { qx = 2 * x - qx; qy = 2 * y - qy; x = p[0] + ox; y = p[1] + oy; add("Q", qx, qy, x, y); }
      else { add("C", p[0] + ox, p[1] + oy, p[2] + ox, p[3] + oy, p[4] + ox, p[5] + oy); x = p[4] + ox; y = p[5] + oy; qx = x; qy = y; }
    }
  }
  return [kinds, points];
}
const colour = (value) => {
  if (!value || value === "none") return undefined;
  const hex = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(value);
  if (!hex) throw new Error("Unknown colour " + value);
  return "#" + (hex[1].length === 3 ? [...hex[1]].map((c) => c + c).join("") : hex[1]).toUpperCase();
};
/** The shapes of one frame: what they are, and their numbers in drawing order. */
function read(markup) {
  const shapes = [], numbers = [], stack = [{ m: [1, 0, 0, 1, 0, 0], o: 1, fill: "#000000" }];
  for (const [, close, tag, raw, self] of markup.matchAll(/<(\/?)(\w+)((?:\s+[\w-]+="[^"]*")*)\s*(\/?)>/g)) {
    if (close) { if (tag === "g") stack.pop(); continue; }
    const a = Object.fromEntries(Array.from(raw.matchAll(/([\w-]+)="([^"]*)"/g), (m) => [m[1], m[2]]));
    const up = stack[stack.length - 1];
    const own = { m: a.transform ? times(up.m, transform(a.transform)) : up.m, o: up.o * Number(a.opacity ?? 1), fill: a.fill ?? up.fill };
    if (tag === "g") { if (!self) stack.push(own); continue; }
    let kind, values;
    if (tag === "path") [kind, values] = outline(a.d);
    else if (tag === "circle") { kind = "E"; values = [a.cx || 0, a.cy || 0, a.r, a.r]; }
    else if (tag === "ellipse") { kind = "E"; values = [a.cx || 0, a.cy || 0, a.rx, a.ry]; }
    else if (tag === "rect") { kind = "R"; values = [a.x || 0, a.y || 0, a.width, a.height, a.rx || 0]; }
    else throw new Error("Unknown shape " + tag);
    const shape = { k: kind }, fill = colour(own.fill), stroke = colour(a.stroke);
    if (fill) shape.f = fill;
    if (stroke) {
      shape.s = stroke;
      if (a["stroke-linecap"] === "round") shape.c = 1;
      if (a["stroke-linejoin"] === "round") shape.j = 1;
      if (a["stroke-dasharray"]) shape.d = a["stroke-dasharray"].match(NUMBER).map(Number);
    }
    shapes.push(shape);
    numbers.push(...own.m.slice(0, 4).map((v) => Math.round(v * TURN)), ...own.m.slice(4).map((v) => Math.round(v * UNIT)),
      Math.round(Math.max(0, Math.min(1, own.o)) * UNIT), ...(stroke ? [Math.round(Number(a["stroke-width"] || 1) * UNIT)] : []),
      ...values.map((v) => Math.round(Number(v) * UNIT)));
    if (numbers.some(Number.isNaN)) throw new Error("Not a number in " + tag + raw);
  }
  return { shapes: JSON.stringify(shapes), numbers };
}
/** Where a shape's own place is in `numbers`: [translate x, translate y, opacity]. */
function places(shapes) {
  const at = []; let i = 0;
  for (const s of JSON.parse(shapes)) {
    at.push([i + 4, i + 5, i + 6]);
    const points = s.k === "E" ? 4 : s.k === "R" ? 5 : [...s.k].reduce((n, c) => n + { M: 2, L: 2, Q: 4, C: 6, Z: 0 }[c], 0);
    i += 7 + (s.s ? 1 : 0) + points;
  }
  return at;
}

export function reel(name) {
  const structs = [], runs = [];
  let last = null;
  for (let i = 0; i < FRAMES; i++) {
    const frame = read(R.frame(name, i / FPS));
    let same = last && last.shapes === frame.shapes;
    if (same) for (const [x, y, o] of last.places) {
      const seen = Math.max(last.numbers[o], frame.numbers[o]) > 5;
      if (seen && Math.hypot(frame.numbers[x] - last.numbers[x], frame.numbers[y] - last.numbers[y]) > JUMP * UNIT) { same = false; break; }
    }
    if (!same) {
      let id = structs.indexOf(frame.shapes);
      if (id < 0) id = structs.push(frame.shapes) - 1;
      runs.push({ s: id, from: i, rows: [] });
    }
    runs[runs.length - 1].rows.push(frame.numbers);
    last = { ...frame, places: same ? last.places : places(frame.shapes) };
  }
  const packed = runs.map(({ s, from, rows }) => ({
    s, from, n: rows.length,
    v: rows[0].map((first, k) => rows.every((row) => row[k] === first) ? first : [first, ...rows.slice(1).map((row, i) => row[k] - rows[i][k])]),
  }));
  return '{"v":1,"fps":' + FPS + ',"frames":' + FRAMES + ',"rest":' + Math.round(R.rest(name) * FPS) + ',"box":' + JSON.stringify(R.box.split(" ").map(Number))
    + ',\n"structs":[\n' + structs.join(",\n") + '],\n"runs":[\n' + packed.map((r) => JSON.stringify(r)).join(",\n") + "]}\n";
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const check = process.argv.includes("--check"), files = new Map(R.names.map((name) => [name + ".json", reel(name)]));
  let have = [];
  try { have = readdirSync(out); } catch { /* first run */ }
  if (check) {
    const bad = [...files].filter(([file, text]) => !have.includes(file) || readFileSync(new URL(file, out), "utf8") !== text).map(([file]) => file)
      .concat(have.filter((file) => !files.has(file)));
    if (bad.length) { console.error("Panda result scenes drifted: " + bad.join(", ") + ". Run node scripts/build_panda_result_scenes.mjs"); process.exit(1); }
    console.log("Checked " + files.size + " Panda result scenes");
  } else {
    mkdirSync(out, { recursive: true });
    have.filter((file) => !files.has(file)).forEach((file) => rmSync(new URL(file, out)));
    for (const [file, text] of files) writeFileSync(new URL(file, out), text);
    console.log("Wrote " + files.size + " Panda result scenes");
  }
}
