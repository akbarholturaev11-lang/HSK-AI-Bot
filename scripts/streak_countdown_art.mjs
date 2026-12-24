// The Panda of the streak countdown (OpenSpec `streak-countdown`): the worried
// one of the reminder card in three lights, and the head of the widgets' last
// hour. The owner approved these drawings on 2026-12-23.
//
// It is the one Panda, on the canonical proportions of the character pack
// (head r29, ears r12, patches at (38,38)), doubled and drawn with light and
// shade. Blur and a rim of light cannot be a VectorDrawable, and a notification
// or a launcher cannot run the Compose rig, so these are pictures. No text and
// no number inside. The Panda is worried, never angry: no scowl, no tears.
//
//   node scripts/streak_countdown_art.mjs          # draw (Chromium) and write
//   node scripts/streak_countdown_art.mjs --check  # CI: fail on drift, no browser
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";

const repo = new URL("../", import.meta.url);
const RES = "android/app/src/main/res/drawable-nodpi/";
const LOCK = "scripts/streak_countdown_art.lock.json";

// Three lights of the card (0, 10 and 20 minutes) and the night of the widget.
const DAY = { fur: ["#FFFFFF", "#FFFBF2", "#EADCC5"], top: null, ink: "#2A2420", hi: "#51473F", ear: "#3A322C", muzzle: ["#FFF6E4", "#F1DBB6"], eye: ["#E4ECF4", "#FFFFFF"], pupil: "#1E1916", blush: ["#F6A3B0", .9], scarf: ["#F0564A", "#C93A34", "#9C2A28"], tooth: "#FFFFFF", drop: ["#BDEBFF", "#35A4EE"], rim: null, nose: "#2A2420", claw: "#776B60" };
const DUSK = { fur: ["#FBF6FB", "#EAE0F0", "#B9A8CE"], top: ["#4A3572", .36], ink: "#1D1628", hi: "#3F3158", ear: "#2A2038", muzzle: ["#F0E0DC", "#C9AFBC"], eye: ["#BBAACF", "#FFFFFF"], pupil: "#150F1E", blush: ["#D987A8", .75], scarf: ["#D84A55", "#A32F45", "#6F1E36"], tooth: "#F7F0FA", drop: ["#D9F3FF", "#5AA9DC"], rim: "#FFC23D", nose: "#1D1628", claw: "#5E4C78" };
const RED = { fur: ["#FFF1EB", "#FFD3C9", "#D9726D"], top: ["#6A0C1A", .5], ink: "#1E0509", hi: "#4B0C16", ear: "#330810", muzzle: ["#FFDCCB", "#F09A92"], eye: ["#FF2F40", "#FF9A8E"], pupil: "#210408", blush: ["#FF5560", .55], scarf: ["#FF4A3F", "#C61F2A", "#7C0E1B"], tooth: "#FFE9E4", drop: ["#FFE0F2", "#D77BB4"], rim: "#FF4B4B", nose: "#1E0509", claw: "#7B2029", glow: [3, .6] };
const NIGHT = { ...RED, top: ["#5A0916", .5], ink: "#170306", hi: "#33080F", ear: "#26050B", muzzle: ["#FFE1CF", "#EFA093"], eye: ["#FF2A3D", "#FF7A74"], blush: ["#FF4A58", .5], rim: "#F03A46", claw: "#6B1A24", glow: [2, .45] };

const T = (transform, inner) => `<g transform="${transform}">${inner}</g>`;
const L = (d, colour, width, more = "") => `<path d="${d}" fill="none" stroke="${colour}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round"${more}/>`;
const D = (d, fill, more = "") => `<path d="${d}" fill="${fill}"${more}/>`;
const E = (x, y, rx, ry, fill, more = "") => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${fill}"${more}/>`;

const HEAD = "M0 -58C35 -58 59 -34 60 1C61 35 36 58 0 58C-36 58 -61 35 -60 1C-59 -34 -35 -58 0 -58Z";

/** One light's parts. Units: the head is 120 wide, its middle at 0,0. */
function kit(c) {
  const defs = [], day = c === DAY, glow = c.glow;
  const add = (tag, attributes, inner) => { const id = "d" + defs.length; defs.push(`<${tag} id="${id}"${attributes}>${inner}</${tag}>`); return `url(#${id})`; };
  const stops = list => list.map(([o, colour, a = 1]) => `<stop offset="${o}" stop-color="${colour}" stop-opacity="${a}"/>`).join("");
  const lin = list => add("linearGradient", ' x1="0" y1="0" x2="0" y2="1"', stops(list));
  const rad = (list, cx, cy, r, units = "") => add("radialGradient", ` cx="${cx}" cy="${cy}" r="${r}"${units}`, stops(list));
  const clip = shape => ` clip-path="${add("clipPath", "", shape)}"`;
  const blur = s => ` filter="${add("filter", ' x="-60%" y="-60%" width="220%" height="220%"', `<feGaussianBlur stdDeviation="${s}"/>`)}"`;

  const fur = rad([[0, c.fur[0]], [.55, c.fur[1]], [1, c.fur[2]]], -10, -8, 78, ' gradientUnits="userSpaceOnUse"');
  const ink = rad([[0, c.hi], [.62, c.ink], [1, c.ink]], .38, .26, .72);
  const muzzleFill = lin([[0, c.muzzle[0]], [1, c.muzzle[1]]]);
  const dropFill = lin([[0, c.drop[0]], [1, c.drop[1]]]);
  const eyeFill = lin([[0, c.eye[0]], [.52, c.eye[1]], [1, c.eye[1]]]);
  const bodyFill = lin([[0, c.fur[2]], [.4, c.fur[1]], [1, c.fur[1]]]);

  const head = E(-43, -44, 24, 24, ink) + E(43, -44, 24, 24, ink) + E(-42, -41, 13, 13, c.ear) + E(42, -41, 13, 13, c.ear)
    + D(HEAD, fur, ` stroke="${c.ink}" stroke-width="5.6"`)
    + `<g${clip(D(HEAD, "#000"))}>` + E(26, 50, 52, 30, c.fur[2], `${blur(12)} opacity="${day ? .55 : .6}"`)
    + (c.top ? `<rect x="-62" y="-62" width="124" height="86" fill="${lin([[0, ...c.top], [.5, c.top[0], c.top[1] * .42], [1, c.top[0], 0]])}"/>`
      : E(-22, -40, 22, 9, "#fff", `${blur(5)} opacity=".9"`)) + "</g>";

  /** gaze and pupil in units; upper and lower lid as [height, tilt] of the eye's half height. */
  const eye = (side, { rx, ry, gaze, pupil, x = 26, y = -4, upper = null, lower = null }) => {
    const lid = (line, shape) => line ? T(`translate(0 ${line[0] * ry}) rotate(${line[1]})`, shape) : "";
    return T(`translate(${side * x} ${y})`, E(0, 0, rx + 6.4, ry + 7.6, c.ink, ` transform="rotate(${side * 9})"`)
      + (glow ? E(0, 1, rx, ry, "#FF3344", `${blur(glow[0])} opacity="${glow[1]}"`) : "")
      + E(0, 0, rx, ry, eyeFill) + `<g${clip(E(0, 0, rx, ry, "#000"))}>`
      + (day ? E(0, -ry * .9, rx * 1.1, ry * .5, "#9FB4CC", `${blur(4)} opacity=".55"`) : E(0, ry * .72, rx * .96, ry * .72, "#fff", ` opacity="${glow ? .22 : .7}"`))
      + E(gaze[0], gaze[1], pupil[0], pupil[1], c.pupil)
      + E(gaze[0] - pupil[0] * .32, gaze[1] - pupil[1] * .4, pupil[0] * .36, pupil[0] * .36, "#fff", c === RED ? ' opacity=".92"' : "")
      + lid(upper, `<rect x="-60" y="-80" width="120" height="80" fill="${c.ink}"/>`)
      + lid(lower, `<path d="M-60 0Q0 0 60 0V80H-60Z" fill="${c.ink}"/>`) + "</g>"
      + (upper || lower ? E(0, 0, rx, ry, "none", ` stroke="${c.ink}" stroke-width="1.8"`) : ""));
  };
  const brow = d => L(d, c.ink, 6.2);
  const muzzle = dx => E(dx, 27, 25, 18.5, muzzleFill)
    + D(`M${dx - 9} 15.5Q${dx} 11.5 ${dx + 9} 15.5Q${dx + 9.6} 19 ${dx + 5} 22.6Q${dx} 26 ${dx - 5} 22.6Q${dx - 9.6} 19 ${dx - 9} 15.5Z`, c.nose)
    + E(dx - 3, 16.4, 3.2, 1.5, "#fff", ` opacity="${c === RED ? .4 : .55}"`);
  const cheek = x => E(x, 21, 9.6, 6.4, c.blush[0], `${blur(1.6)} opacity="${c.blush[1]}"`);
  const grimace = () => {
    const d = "M-13 40Q-3 35.6 6 33Q14 30.6 18.4 33.4Q19.6 41.6 12 45Q2 48.4 -9 45.6Q-14 43.6 -13 40Z";
    return D(d, c.tooth) + `<g${clip(D(d, "#000"))}>` + L("M-14 42.6Q3 41 20 37.4M-4 34V50M5 30V50M13 28V46", c.ink, 1.7, ' opacity=".5"') + "</g>" + L(d, c.ink, 4);
  };
  const wobble = L("M-15 40Q-11 33.4 -6.4 38Q-2 42.6 2 37.4Q6.4 32.6 10 38Q12.4 41.4 15.6 37.4", c.ink, 4.6);
  const body = () => D("M-66 150C-66 92 -50 62 -30 50H30C50 62 66 92 66 150Z", bodyFill, ` stroke="${c.ink}" stroke-width="5.6"`)
    + D("M-41 45Q0 74 41 45L43 60Q0 92 -43 60Z", lin([[0, c.scarf[1]], [.45, c.scarf[0]], [1, c.scarf[1]]])) + L("M-38 61Q0 86 38 61", c.scarf[2], 2, ' opacity=".55"')
    + D("M12 72L30 66Q36 84 37 104L18 108Q17 88 12 72Z", lin([[0, c.scarf[2]], [.4, c.scarf[1]], [1, c.scarf[0]]]));
  const arm = d => L(d, c.ink, 25);
  const paw = (x, y, turn, s) => T(`translate(${x} ${y}) rotate(${turn}) scale(${s})`,
    D("M-15 8C-18 -6 -12 -19 0 -19C12 -19 18 -6 15 8C13 18 -13 18 -15 8Z", ink) + L("M-6.4 -13.4V-7M0.4 -15V-8M7 -13.4V-7", c.claw, 2.5));
  /** One drop of effort beside the head, never under an eye. */
  const drop = (x, y, s, turn) => T(`translate(${x} ${y}) rotate(${turn}) scale(${s})`,
    D("M0 -15C4.6 -7 9 -2.4 9 3.6A9 9 0 0 1 -9 3.6C-9 -2.4 -4.6 -7 0 -15Z", dropFill, ` stroke="${c.ink}" stroke-opacity="${day ? .16 : .3}" stroke-width="1"`)
    + L("M-5 3.4a5.2 5.2 0 0 0 3.4 5", "#fff", 2.2, ' opacity=".95"'));

  /** `art` takes the rim of light from above; `free` stays out of it. */
  const picture = (art, free, at, width, height) => {
    const rim = c.rim ? `<feOffset in="SourceAlpha" dx="0" dy="7" result="o"/><feGaussianBlur in="o" stdDeviation="3.4" result="ob"/><feComposite in="SourceAlpha" in2="ob" operator="out" result="r1"/><feFlood flood-color="${c.rim}"/><feComposite in2="r1" operator="in" result="r2"/><feComponentTransfer in="r2" result="rim"><feFuncA type="linear" slope="1.5"/></feComponentTransfer>` : "";
    const lit = add("filter", ' x="-10%" y="-10%" width="120%" height="120%" color-interpolation-filters="sRGB"',
      `<feMorphology in="SourceAlpha" operator="dilate" radius="1.4" result="d"/><feFlood flood-color="#fff" flood-opacity="${day ? .5 : 0}"/><feComposite in2="d" operator="in" result="edge"/>${rim}<feMerge><feMergeNode in="edge"/><feMergeNode in="SourceGraphic"/>${c.rim ? '<feMergeNode in="rim"/>' : ""}</feMerge>`);
    return `<svg viewBox="0 0 ${width} ${height}" xmlns="http://www.w3.org/2000/svg"><defs>${defs.join("")}</defs><g filter="${lit}">${T(at, art)}</g>${free ? T(at, free) : ""}</svg>`;
  };
  return { head, eye, brow, muzzle, cheeks: () => cheek(-43) + cheek(43), grimace, wobble, body, arm, paw, drop, picture };
}

/** Worried: brows up, wide eyes that look at the clock, a paw at the mouth, one drop. */
function worried(light) {
  const k = kit(light);
  return { k,
    face: k.head + k.eye(-1, { rx: 18.5, ry: 23, gaze: [4.6, 1], pupil: [6.4, 9.4] })
      + k.eye(1, { rx: 17.5, ry: 21, gaze: [-5.6, 1], pupil: [6.4, 9.4], upper: [-.5, 17], lower: [.62, -9] })
      + k.brow("M-47 -31Q-36 -43 -16 -45") + k.brow("M13 -44Q28 -45 47 -27") + k.cheeks() + k.muzzle(1) + k.grimace(),
    paw: k.arm("M-66 146Q-62 92 -34 66") + k.paw(-25, 55, 34, 1.02),
    drop: k.drop(57, -40, 1.14, 20) };
}
/** The open card's picture, 110 dp. */
const card = light => { const { k, face, paw, drop } = worried(light), turn = "rotate(-4 0 60)";
  return k.picture(k.body() + k.arm("M66 146Q66 108 46 86") + T(turn, face) + paw, T(turn, drop), "translate(120 116) scale(1.43)", 240, 240); };
/** The folded card's picture, 48 dp: only the face, so it can still be read. */
const mark = light => { const { k, face, paw, drop } = worried(light);
  return k.picture(T("rotate(-4)", face) + paw, T("rotate(-4)", drop), "translate(120 133) scale(1.62)", 240, 240); };
/** The widgets' last hour: the head alone, sunk into the dark; the layouts cut it by the card's bottom edge. */
const lastHour = () => { const k = kit(NIGHT), e = { rx: 19.5, ry: 23, pupil: [7.4, 9.6] };
  return k.picture(k.head + k.eye(-1, { ...e, gaze: [3, 3], upper: [-.72, -13] }) + k.eye(1, { ...e, gaze: [-3, 3], upper: [-.72, 13] })
    + k.brow("M-47 -29Q-34 -42 -13 -46") + k.brow("M47 -29Q34 -42 13 -46") + k.cheeks() + k.muzzle(0) + k.wobble, "", "translate(82.6 82.6) scale(1.18)", 165.2, 155.76); };

/** File name -> its drawing and its size in pixels (4 px a dp, 3.3 for the widget's largest). */
export const PICTURES = {
  streak_panda_card_1: [card(DAY), 440, 440], streak_panda_card_2: [card(DUSK), 440, 440], streak_panda_card_3: [card(RED), 440, 440],
  streak_panda_mark_1: [mark(DAY), 192, 192], streak_panda_mark_2: [mark(DUSK), 192, 192], streak_panda_mark_3: [mark(RED), 192, 192],
  streak_panda_last_hour: [lastHour(), 560, 528],
};
const sha = data => createHash("sha256").update(data).digest("hex");
const file = name => new URL(RES + name + ".webp", repo);

if (process.argv[1]?.endsWith("streak_countdown_art.mjs")) {
  if (process.argv.includes("--check")) {
    // A browser does not give the same bytes twice, so the lock ties each picture to the drawing it was made from.
    const lock = JSON.parse(readFileSync(new URL(LOCK, repo), "utf8"));
    const stale = Object.entries(PICTURES).filter(([name, [svg]]) => lock[name]?.drawing !== sha(svg) || lock[name]?.picture !== sha(readFileSync(file(name))));
    if (stale.length || Object.keys(lock).length !== Object.keys(PICTURES).length) {
      console.error("Stale streak countdown art: " + stale.map(([name]) => name).join(", ") + "; run node scripts/streak_countdown_art.mjs");
      process.exit(1);
    }
  } else {
    const { chromium } = createRequire(import.meta.url)("playwright");
    const browser = await chromium.launch(), page = await browser.newPage(), lock = {};
    mkdirSync(new URL(RES, repo), { recursive: true });
    for (const [name, [svg, width, height]] of Object.entries(PICTURES)) {
      // Drawn at twice the size and scaled down, so thin lines stay smooth.
      const data = await page.evaluate(async ([svg, width, height]) => {
        const image = new Image();
        image.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg.replace("<svg ", `<svg width="${width * 2}" height="${height * 2}" `));
        await image.decode();
        const canvas = Object.assign(document.createElement("canvas"), { width, height }), at = canvas.getContext("2d");
        at.imageSmoothingQuality = "high";
        at.drawImage(image, 0, 0, width, height);
        return canvas.toDataURL("image/webp", .9);
      }, [svg, width, height]);
      const picture = Buffer.from(data.split(",")[1], "base64");
      writeFileSync(file(name), picture);
      lock[name] = { drawing: sha(svg), picture: sha(picture) };
    }
    await browser.close();
    writeFileSync(new URL(LOCK, repo), JSON.stringify(lock, null, 2) + "\n");
  }
  console.log((process.argv.includes("--check") ? "Checked " : "Wrote ") + Object.keys(PICTURES).length + " countdown pictures");
}
