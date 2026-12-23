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
import { presenceIcons, presencePoses } from "./panda_presence_art.mjs";
import { counterFlame, widgetScenes } from "./widget_scene_art.mjs";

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

const argb = (hex, alpha) => {
  const [, digits] = hex.match(/^#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})$/) || [];
  if (!digits) throw new Error("Unsupported gradient colour " + hex);
  const full = digits.length === 3 ? Array.from(digits, d => d + d).join("") : digits;
  return "#" + Math.round(alpha * 255).toString(16).padStart(2, "0").toUpperCase() + full.toUpperCase();
};
/** The picture's gradients by id, as <gradient> rows; only user-space coordinates are understood. */
function gradients(svg) {
  const found = {};
  for (const [, kind, raw, inner] of svg.matchAll(/<(linear|radial)Gradient\b([^>]*)>(.*?)<\/\1Gradient>/g)) {
    const a = attrs(raw);
    if (a.gradientUnits !== "userSpaceOnUse") throw new Error("Unsupported gradient units");
    const where = kind === "linear"
      ? { type: "linear", startX: fmt(a.x1), startY: fmt(a.y1), endX: fmt(a.x2), endY: fmt(a.y2) }
      : { type: "radial", centerX: fmt(a.cx), centerY: fmt(a.cy), gradientRadius: fmt(a.r) };
    const items = Array.from(inner.matchAll(/<stop\b([^>]*)\/>/g), m => attrs(m[1]))
      .map(stop => "    <item " + out({ offset: fmt(stop.offset), color: argb(stop["stop-color"], +(stop["stop-opacity"] ?? 1)) }) + " />");
    found[a.id] = ["<gradient " + out(where) + ">", ...items, "</gradient>"];
  }
  return found;
}

export function drawable(svg, name) {
  const paints = gradients(svg);
  svg = svg.replace(/<defs>.*?<\/defs>/gs, "");
  const view = (svg.match(/viewBox="([^"]+)"/) || [])[1];
  if (!view) throw new Error("No viewBox: " + name);
  const [minX, minY, w, h] = view.split(/\s+/).map(Number);
  const rows = [
    '<?xml version="1.0" encoding="utf-8"?>',
    "<!-- Generated from the HSK AI web character pack (ALR-28: one Panda). Run scripts/sync_panda_pose_drawables.mjs. -->",
    '<vector xmlns:android="http://schemas.android.com/apk/res/android" ' +
      (Object.keys(paints).length ? 'xmlns:aapt="http://schemas.android.com/aapt" ' : "") +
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
    const paint = paints[(fill.match(/^url\(#(\w+)\)$/) || [])[1]];
    if (paint) {
      if (alpha !== 1) p.fillAlpha = fmt(alpha);
    } else if (fill !== "none") {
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
    if (paint) {
      const inner = pad() + "    ";
      rows.push(pad() + "<path " + out(p) + ">", inner + '<aapt:attr name="android:fillColor">',
        ...paint.map(row => inner + "    " + row), inner + "</aapt:attr>", pad() + "</path>");
    } else rows.push(pad() + "<path " + out(p) + " />");
    for (let i = 0; i < moves.length; i++) { depth--; rows.push(pad() + "</group>"); }
  }
  if (minX || minY) { depth--; rows.push(pad() + "</group>"); }
  return rows.concat("</vector>", "").join("\n");
}

const check = process.argv.includes("--check");
const stale = [];
// Home presence (cards and launcher faces): the pack's Panda with stronger expressions.
const art = Object.entries({ ...presencePoses(H), ...presenceIcons(H) }).map(([name, svg]) => [name, () => svg]);
// The widget's scenes that Android draws today; the others join with their screens.
const SCENES = Array.from({length: 20}, (_, i) => i + 1);
const scenes = widgetScenes(H);
const outputs = Object.entries(POSES).concat(art).map(([name, build]) => ["panda_pose_" + name, build])
  .concat(SCENES.map(n => ["widget_scene_" + n, scenes[n]]), [["widget_scene_flame", counterFlame]]);
for (const [name, build] of outputs) {
  const file = new URL("android/app/src/main/res/drawable/" + name + ".xml", repo);
  const wanted = drawable(build(), name);
  if (check) {
    let have = "";
    try { have = readFileSync(fileURLToPath(file), "utf8"); } catch (_) {}
    if (have !== wanted) stale.push(file.pathname);
  } else writeFileSync(file, wanted);
}
if (stale.length) { console.error("Outdated Panda artwork:\n" + stale.join("\n")); process.exit(1); }
console.log((check ? "Checked " : "Wrote ") + outputs.length + " Panda drawables");
