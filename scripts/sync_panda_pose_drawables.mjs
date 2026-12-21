// ALR-28 (owner 2026-12-15): one Panda everywhere. Android art that cannot run
// the Compose rig (the home-screen widget, notifications, small icons) is a
// VectorDrawable generated from the same web character pack the lesson, the
// course and the stories draw. Never draw or export a panda by hand.
//
//   node scripts/sync_panda_pose_drawables.mjs          # write
//   node scripts/sync_panda_pose_drawables.mjs --check  # CI: fail on drift
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const repo = new URL("../", import.meta.url);
const read = path => readFileSync(new URL(path, repo), "utf8");
const context = vm.createContext({ window: {} });
vm.runInContext(read("app/static/assets/characters/hsk-character-pack.js"), context);
const H = context.window.HSKCharacters;
const css = read("app/static/assets/characters/hsk-character-pack.css");
const classOpacity = name => {
  const match = css.match(new RegExp("\\." + name + "\\{opacity:([.\\d]+)"));
  return match ? Number(match[1]) : 1;
};

/** The poses Android may draw outside Compose; each is the pack's own. */
export const POSES = {
  idle: () => H.pandaRig("idle", "idle"),
  complete: () => H.pandaRig("correct", "complete"),
  trophy: () => H.pandaRig("correct", "trophy"),
  gift: () => H.pandaRig("correct", "gift"),
  fist: () => H.pandaRig("proud", "correct"),
  surprise: () => H.pandaRig("idle", "surprise"),
  laugh: () => H.pandaRig("idle", "laugh"),
  worried: () => H.pandaRig("wrong", "idle"),
  wave: () => H.pandaWardrobe("guide", "wave"),
  point: () => H.pandaWardrobe("guide", "point"),
  read: () => H.pandaWardrobe("guide", "read"),
  write: () => H.pandaWardrobe("guide", "write"),
  think: () => H.pandaWardrobe("guide", "think"),
  cheer: () => H.pandaWardrobe("guide", "cheer"),
  hug: () => H.pandaWardrobe("guide", "hug"),
};

const attrs = raw => Object.fromEntries(Array.from(raw.matchAll(/([\w-]+)="([^"]*)"/g), m => [m[1], m[2]]));
const out = (obj) => Object.entries(obj).map(([k, v]) => 'android:' + k + '="' + v + '"').join(" ");
const fmt = n => String(Math.round(Number(n) * 1000) / 1000);

function ellipsePath(a) {
  const x = +a.cx, y = +a.cy, rx = +(a.rx ?? a.r), ry = +(a.ry ?? a.r);
  if (!(rx > 0 && ry > 0)) throw new Error("Invalid ellipse");
  return `M${fmt(x - rx)},${fmt(y)} A${fmt(rx)},${fmt(ry)} 0,1 0 ${fmt(x + rx)},${fmt(y)} A${fmt(rx)},${fmt(ry)} 0,1 0 ${fmt(x - rx)},${fmt(y)} Z`;
}
function rectPath(a) {
  const x = +(a.x ?? 0), y = +(a.y ?? 0), w = +a.width, h = +a.height, r = Math.min(+(a.rx ?? 0), w / 2, h / 2);
  if (!(w > 0 && h > 0)) throw new Error("Invalid rect");
  if (!r) return `M${fmt(x)},${fmt(y)} h${fmt(w)} v${fmt(h)} h${fmt(-w)} Z`;
  return `M${fmt(x + r)},${fmt(y)} h${fmt(w - 2 * r)} a${fmt(r)},${fmt(r)} 0 0 1 ${fmt(r)},${fmt(r)} v${fmt(h - 2 * r)}` +
    ` a${fmt(r)},${fmt(r)} 0 0 1 ${fmt(-r)},${fmt(r)} h${fmt(-(w - 2 * r))} a${fmt(r)},${fmt(r)} 0 0 1 ${fmt(-r)},${fmt(-r)}` +
    ` v${fmt(-(h - 2 * r))} a${fmt(r)},${fmt(r)} 0 0 1 ${fmt(r)},${fmt(-r)} Z`;
}
/** SVG transform list -> VectorDrawable groups, outermost first. */
function groups(t) {
  if (!t) return [];
  const list = [];
  for (const [, op, args] of t.matchAll(/(translate|rotate|scale)\(([^)]*)\)/g)) {
    const n = args.trim().split(/[\s,]+/).map(Number);
    if (op === "translate") list.push({ translateX: fmt(n[0]), translateY: fmt(n[1] ?? 0) });
    else if (op === "rotate") list.push({ rotation: fmt(n[0]), pivotX: fmt(n[1] ?? 0), pivotY: fmt(n[2] ?? 0) });
    else list.push({ scaleX: fmt(n[0]), scaleY: fmt(n[1] ?? n[0]) });
  }
  if (!list.length || t.replace(/(translate|rotate|scale)\([^)]*\)/g, "").trim()) throw new Error("Unsupported SVG transform: " + t);
  return list;
}

export function drawable(svg, name) {
  const view = (svg.match(/viewBox="([^"]+)"/) || [])[1];
  if (!view) throw new Error("No viewBox: " + name);
  const [minX, minY, w, h] = view.split(/\s+/).map(Number);
  const rows = [
    '<?xml version="1.0" encoding="utf-8"?>',
    "<!-- Generated from the HSK AI web character pack (ALR-28: one Panda). Run scripts/sync_panda_pose_drawables.mjs. -->",
    '<vector xmlns:android="http://schemas.android.com/apk/res/android" ' +
      out({ width: fmt(w) + "dp", height: fmt(h) + "dp", viewportWidth: fmt(w), viewportHeight: fmt(h) }) + ">",
  ];
  let depth = 1;
  const pad = () => "    ".repeat(depth);
  if (minX || minY) { rows.push(pad() + "<group " + out({ translateX: fmt(-minX), translateY: fmt(-minY) }) + ">"); depth++; }
  const stack = [{ opacity: 1, fill: undefined, opened: 0, skip: false }];
  for (const [, close, tag, raw, self] of svg.matchAll(/<(\/?)(\w+)\b([^>]*?)(\/?)>/g)) {
    const top = stack[stack.length - 1];
    if (tag === "svg" || tag === "defs") continue;
    if (close) {
      if (tag !== "g") continue;
      const frame = stack.pop();
      for (let i = 0; i < frame.opened; i++) { depth--; rows.push(pad() + "</group>"); }
      continue;
    }
    const a = attrs(raw);
    if (tag === "g") {
      const cls = a.class || "";
      // Hidden states the pack's pages switch with CSS (the smile eyes of a guide).
      const skip = top.skip || /\bpd-smile\b/.test(cls);
      const frame = { opacity: top.opacity * (a.opacity ? +a.opacity : 1), fill: a.fill ?? top.fill, opened: 0, skip };
      if (!skip) for (const g of groups(a.transform)) { rows.push(pad() + "<group " + out(g) + ">"); depth++; frame.opened++; }
      if (!self) stack.push(frame);
      continue;
    }
    if (top.skip) continue;
    if (!["path", "circle", "ellipse", "rect"].includes(tag)) throw new Error("Unsupported SVG element <" + tag + "> in " + name);
    const pathData = tag === "path" ? a.d : tag === "rect" ? rectPath(a) : ellipsePath(a);
    // The pack's CSS opacity wins over the inline attribute, as in the browser.
    const cssOpacity = a.class ? classOpacity(a.class.split(/\s+/)[0]) : 1;
    const own = cssOpacity !== 1 ? cssOpacity : (a.opacity ? +a.opacity : 1);
    const alpha = top.opacity * own * (a["fill-opacity"] ? +a["fill-opacity"] : 1);
    const fill = a.fill ?? top.fill ?? (a.stroke ? "none" : "#000000");
    const p = { pathData };
    if (fill !== "none") {
      if (!/^#[0-9A-Fa-f]{3,8}$/.test(fill)) throw new Error("Unsupported fill " + fill + " in " + name);
      p.fillColor = fill;
      if (alpha !== 1) p.fillAlpha = fmt(alpha);
    }
    if (a.stroke && a.stroke !== "none") {
      p.strokeColor = a.stroke;
      p.strokeWidth = a["stroke-width"] ?? 1;
      if (a["stroke-linecap"]) p.strokeLineCap = a["stroke-linecap"];
      if (a["stroke-linejoin"]) p.strokeLineJoin = a["stroke-linejoin"];
      if (alpha !== 1) p.strokeAlpha = fmt(alpha);
    }
    const moves = groups(a.transform);
    for (const g of moves) { rows.push(pad() + "<group " + out(g) + ">"); depth++; }
    rows.push(pad() + "<path " + out(p) + " />");
    for (let i = 0; i < moves.length; i++) { depth--; rows.push(pad() + "</group>"); }
  }
  if (minX || minY) { depth--; rows.push(pad() + "</group>"); }
  return rows.concat("</vector>", "").join("\n");
}

/**
 * Home presence launcher icons: the same pack Panda, framed on its head and
 * shoulders so the face still reads at launcher size. Only the viewBox moves;
 * every path is the pack's own.
 */
export const FACE_VIEW = "12 2 76 76";
export const FACES = {
  facecalm: () => H.pandaRig("idle", "idle"),
  facesurprise: () => H.pandaRig("idle", "surprise"),
  faceworried: () => H.pandaRig("wrong", "idle"),
  facesleepy: () => H.pandaRig("dismissive", "idle"),
};
const framed = svg => svg.replace(/viewBox="[^"]+"/, 'viewBox="' + FACE_VIEW + '"');

const check = process.argv.includes("--check");
const stale = [];
const outputs = Object.entries(POSES).concat(Object.entries(FACES).map(([name, build]) => [name, () => framed(build())]));
for (const [name, build] of outputs) {
  const file = new URL("android/app/src/main/res/drawable/panda_pose_" + name + ".xml", repo);
  const wanted = drawable(build(), name);
  if (check) {
    let have = "";
    try { have = readFileSync(fileURLToPath(file), "utf8"); } catch (_) {}
    if (have !== wanted) stale.push(file.pathname);
  } else writeFileSync(file, wanted);
}
if (stale.length) { console.error("Outdated Panda artwork:\n" + stale.join("\n")); process.exit(1); }
console.log((check ? "Checked " : "Wrote ") + outputs.length + " Panda pose drawables");
