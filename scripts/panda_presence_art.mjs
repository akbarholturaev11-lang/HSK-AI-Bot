// Home presence art (HOME_PRESENCE_CONTRACT.md §6): the one Panda with stronger
// faces and props for the home-screen cards and the launcher icon.
//
// Nothing here redraws the character. The head, ears, muzzle, cheeks, body and
// scarf are cut out of the pack's own SVG, so a change of the pack changes
// these too. This file only adds what a small picture needs to be read at a
// glance: larger eyes with a gaze and lids, brows on the forehead, a mouth,
// paws and one prop that names the situation.
//
// Rules: the Panda never cries, scolds or threatens. A sweat drop is effort,
// drawn beside the head and never under an eye.
//
// scripts/sync_panda_pose_drawables.mjs turns the result into VectorDrawables.

const INK = "#29241F", FUR = "#FFFDF7", SHADE = "#D9BE94", MUZZLE = "#FFF2D9", BLUSH = "#F2B4BC";
const LIP = "#9A4036", TONGUE = "#F49B91", RED = "#E04A40", RED2 = "#B23530", GOLD = "#E9A916", CREAM = "#FFF8E8";

/** The pack's own parts, cut from one guide pose. */
function parts(H) {
  const svg = H.pandaWardrobe("guide", "read");
  const cut = (from, to) => {
    const start = svg.indexOf(from), end = svg.indexOf(to, start + from.length);
    if (start < 0 || end < 0) throw new Error("Pack layout changed near " + from);
    return svg.slice(start, end);
  };
  const head = cut('<g class="hp-ears">', '<g class="pd-open-eyes">');
  const patches = head.match(/<ellipse cx="(?:38|62)" cy="38" rx="9" ry="12"[^>]*\/>/g) || [];
  if (patches.length !== 2) throw new Error("Pack eye patches changed");
  return {
    body: cut('<g class="hp-feet">', '<g class="hp-head">'),
    // The eye patches are drawn again with the expression, a little larger.
    head: head.replace(patches[0], "").replace(patches[1], ""),
    muzzle: cut('<ellipse cx="50" cy="53"', '<g class="hp-jaw">'),
    cheeks: '<ellipse cx="30" cy="50" rx="4.5" ry="3" fill="' + BLUSH + '"/><ellipse cx="70" cy="50" rx="4.5" ry="3" fill="' + BLUSH + '"/>',
  };
}

const ellipse = (cx, cy, rx, ry, fill, more = "") => `<ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" fill="${fill}"${more}/>`;
const line = (d, colour, width) => `<path d="${d}" fill="none" stroke="${colour}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round"/>`;
const shape = (d, fill, more = "") => `<path d="${d}" fill="${fill}"${more}/>`;
const at = (transform, inner) => `<g transform="${transform}">${inner}</g>`;
const arm = d => line(d, INK, 10);
const paw = (x, y, r = 0, rx = 7, ry = 5.8) => ellipse(x, y, rx, ry, INK, ` transform="rotate(${r} ${x} ${y})"`);

/**
 * One eye. `gaze` moves the pupil, `lid` (0..1) lowers the upper lid and a
 * positive `slope` lets its outer end hang (tired, sad); a negative one would
 * scowl, so none uses it. The lid is patch-coloured and follows the eye.
 */
function eye(x, { w = 6.6, h = 8, pupil = [3.7, 4.8], gaze = [0, 0], lid = 0, slope = 0, shine = 1, closed = "", tilt = 12 } = {}) {
  const side = x < 50 ? -1 : 1, y = 38;
  let out = ellipse(x, y, 10.6, 13.6, INK, ` transform="rotate(${side * tilt} ${x} ${y})"`);
  if (closed) {
    const bend = closed === "happy" ? -6 : 5;
    return out + line(`M${x - 5.5} ${y + (bend < 0 ? 2 : -1)} q5.5 ${bend} 11 0`, "#FFFFFF", 2.8);
  }
  out += ellipse(x, y, w, h, "#FFFFFF");
  const px = x + gaze[0], py = y + gaze[1];
  out += ellipse(px, py, pupil[0], pupil[1], INK);
  if (shine) out += ellipse(px - pupil[0] * 0.32, py - pupil[1] * 0.4, pupil[0] * 0.36, pupil[0] * 0.36, "#FFFFFF");
  if (shine > 1) out += ellipse(px + pupil[0] * 0.38, py + pupil[1] * 0.38, pupil[0] * 0.2, pupil[0] * 0.2, "#FFFFFF")
    + line(`M${px - pupil[0] * 0.55} ${py + pupil[1] * 0.55} q${pupil[0] * 0.45} ${pupil[1] * 0.28} ${pupil[0] * 0.8} ${pupil[1] * 0.12}`, "#FFFFFF", 0.9);
  if (lid > 0) {
    if (slope < 0) throw new Error("The Panda does not scowl");
    const W = w + 0.7, HH = h + 0.7, edge = y - h + 2 * h * lid;
    const end = (dir, drop) => { const at = edge + drop; return [x + dir * W * Math.sqrt(Math.max(0, 1 - ((at - y) / HH) ** 2)), at]; };
    const [lx, ly] = end(-1, -side * slope), [rx, ry] = end(1, side * slope);
    const f = n => Math.round(n * 100) / 100;
    out += shape(`M${f(lx)} ${f(ly)} A${f(W)} ${f(HH)} 0 ${(ly + ry) / 2 > y ? 1 : 0} 1 ${f(rx)} ${f(ry)} Z`, INK);
  }
  return out;
}

/** A brow on the forehead. `inner` lifts the inner end (worry, hope), negative lowers it (focus). */
function brow(x, { y = 19, inner = 0, arch = 3 } = {}) {
  const side = x < 50 ? -1 : 1;
  return at(`rotate(${side * inner} ${x} ${y})`, line(`M${x - 5.5} ${y} q5.5 ${-arch} 11 0`, INK, 3.1));
}

const MOUTHS = {
  smile: line("M43.5 57 q6.5 5.6 13 0", INK, 2.6),
  smirk: line("M44.5 58.6 q6.5 2.6 12 -2.6", INK, 2.6),
  flat: line("M44.5 58.8 L56 57.6", INK, 2.7),
  frown: line("M44 60.4 q6 -5 12 0", INK, 2.7),
  wobble: line("M43 58.6 q1.75 -3 3.5 0 t3.5 0 t3.5 0 t3.5 0", INK, 2.5),
  o: ellipse(50, 59, 3.4, 3.8, LIP),
  snore: ellipse(50, 58.6, 2.7, 2.9, LIP),
  gasp: ellipse(50, 60, 5.4, 6.2, LIP) + ellipse(50, 63.4, 3.3, 2.3, TONGUE),
  open: shape("M42.5 55.5 Q50 58 57.5 55.5 Q56.8 64.6 50 64.6 Q43.2 64.6 42.5 55.5Z", LIP) + ellipse(50, 62.4, 3.6, 1.9, TONGUE),
  grit: `<rect x="41.6" y="54.6" width="16.8" height="7.6" rx="3.4" fill="#FFFFFF" stroke="${INK}" stroke-width="2.2"/>`
    + line("M45.8 55.6 V61.2 M50 55.6 V61.2 M54.2 55.6 V61.2 M43 58.4 H57", INK, 1.1),
};

/** The head: the pack's shapes with one expression. `front` lies on the face, `cap` on the head. */
function face(p, { left = {}, right = {}, brows = null, mouth = "smile", cap = "", front = "", cheeks = p.cheeks } = {}) {
  const pair = brows || [{}, {}];
  return p.head + eye(38, left) + eye(62, right) + brow(38, pair[0]) + brow(62, pair[1])
    + p.muzzle + MOUTHS[mouth] + cheeks + cap + front;
}
const both = e => ({ left: e, right: e });
const same = b => [b, b];

/** A streak flame in the app's own flame shape; `mood` picks its colours. */
function flame(x, y, scale, mood = "lit") {
  const [outer, core] = { lit: ["#FF8A1F", "#FFD54A"], small: ["#FF8A1F", "#FFE07A"], out: ["#9AA3B2", "#C6CDD8"] }[mood];
  return at(`translate(${x} ${y}) scale(${scale})`,
    shape("M12,1C17,8 22,13 22,20C22,26 18,31 12,31C6,31 2,27 2,21C2,16 4,12 7,8C7,12 8,14 10,15C9,10 11,6 12,1Z", outer)
    + shape("M12,17C14,20 17,22 17,25C17,28.6 14.8,30 12,30C9.2,30 7,28.6 7,25C7,22 10,20 12,17Z", core));
}
const drop = (x, y, scale = 1, turn = 0) => at(`translate(${x} ${y}) rotate(${turn}) scale(${scale})`,
  shape("M0,-6 C3.4,-1.6 4.4,0.6 4.4,2.6 A4.4,4.4 0 0 1 -4.4,2.6 C-4.4,0.6 -3.4,-1.6 0,-6Z", "#8FDCF7") + ellipse(-1.5, 2.4, 1.1, 1.6, "#E4F8FF"));
const zed = (x, y, s, colour) => line(`M${x} ${y} h${s} l${-s} ${s * 1.15} h${s}`, colour, s * 0.32);
const plaster = (x, y, turn, scale = 1) => at(`translate(${x} ${y}) rotate(${turn}) scale(${scale})`,
  `<rect x="-9" y="-3.4" width="18" height="6.8" rx="3.4" fill="#F7C98B" stroke="#C98B45" stroke-width="1"/>`
  + `<rect x="-3.2" y="-3" width="6.4" height="6" rx="1" fill="#FFE9C9"/>`);

function pose(p, { head, back = "", front = "", headTurn = "", place = "", behind = "", over = "", body = p.body, shadow = true }) {
  const figure = back + body + (headTurn ? at(headTurn, head) : head) + front;
  return '<svg viewBox="0 -4 100 114">' + behind + (shadow ? ellipse(50, 103, 27, 5, "#211D17", ' opacity=".18"') : "")
    + (place ? at(place, figure) : figure) + over + "</svg>";
}

/** Card poses. Each one names a single situation; the text beside it says the same thing. */
export function presencePoses(H) {
  const p = parts(H);
  const restLeft = shape("M30 64q-12 4-13 18q7 5 13 1q1-10 4-15Z", INK);
  const restRight = shape("M70 64q12 4 13 18q-7 5-13 1q-1-10-4-15Z", INK);
  const clock = at("translate(85.5 47)", line("M-6 9 L-8.5 12.5 M6 9 L8.5 12.5", INK, 2.4)
    + shape("M-10.6,-5.4 A5,5 0 0 1 -3.6,-10.8Z M10.6,-5.4 A5,5 0 0 0 3.6,-10.8Z", GOLD) + ellipse(0, 0, 10.6, 10.6, RED)
    + ellipse(0, 0, 7.9, 7.9, CREAM) + line("M0 -5 V0 L3.8 2.4", INK, 1.9) + line("M-3.4 -15.6 l-1.4 -3 M3.4 -15.6 l1.4 -3", GOLD, 1.8));
  const hourglass = at("translate(87 46) rotate(8)", `<rect x="-8" y="-13.4" width="16" height="3.6" rx="1.6" fill="${GOLD}"/><rect x="-8" y="9.8" width="16" height="3.6" rx="1.6" fill="${GOLD}"/>`
    + shape("M-6,-10 H6 Q6,-3 1.2,0 Q6,3 6,10 H-6 Q-6,3 -1.2,0 Q-6,-3 -6,-10Z", "#E8F6FF", ' stroke="#8A6A2A" stroke-width="1.2"')
    + shape("M-1.6,-3.2 H1.6 L0,-1Z M-5.2,9.4 Q-4.6,3.4 0,2.4 Q4.6,3.4 5.2,9.4Z", RED));
  const raised = arm("M69 73Q87 74 87 62") + paw(87, 60, -6);
  const cup = at("translate(50 71)", shape("M-13,-8 H13 V2 Q13,11 4,11 H-4 Q-13,11 -13,2Z", RED) + ellipse(0, -8, 13, 3.4, "#7A3A1C")
    + ellipse(0, -8, 13, 3.4, "none", ` stroke="${CREAM}" stroke-width="1.6"`) + line("M-8 -3 V3", "#F5B5A8", 1.8));
  const steam = colour => line("M83 70 q-3.6 -4.5 0 -9 t0 -9 M91 65 q-3.6 -4.5 0 -9 t0 -9", colour, 2.4);
  const nightcap = shape("M27 20 Q38 -3 62 3 Q83 8 89 29 Q78 21 70 19 Q48 9 27 20Z", "#7C8BF2") + shape("M56 2.2 Q81 6 89 29 Q78 21 70 19 Q66 9 56 2.2Z", "#5C6BDC")
    + line("M28 21 Q48 10 70 19", "#C9D1FF", 5.6) + ellipse(43, 9, 1.7, 1.7, "#FFE07A") + ellipse(57, 8, 1.7, 1.7, "#FFE07A") + ellipse(73, 13, 1.7, 1.7, "#FFE07A") + ellipse(89, 31, 4.4, 4.4, "#FFE07A");
  const umbrella = shape("M2,22 Q6,-3 50,-3 Q94,-3 98,22 Q90,16 82,22 Q74,16 66,22 Q58,16 50,22 Q42,16 34,22 Q26,16 18,22 Q10,16 2,22Z", RED)
    + shape("M34,22 Q38,2 50,-3 Q62,2 66,22 Q58,16 50,22 Q42,16 34,22Z", "#F2695E");
  const rain = line("M6 34 l-2 7 M95 34 l-2 7 M3 56 l-2 7 M97 58 l-2 7 M12 76 l-2 7 M90 78 l-2 7", "#8FDCF7", 2.4);
  const spyglass = at("rotate(-9 38 38)", `<rect x="16" y="31.4" width="24" height="13.2" rx="3" fill="${GOLD}"/><rect x="-1" y="29" width="19" height="18" rx="3.4" fill="${RED}"/>`
    + `<rect x="-3.4" y="27.4" width="5" height="21.2" rx="2.4" fill="${GOLD}"/><rect x="3" y="32" width="12" height="2.6" rx="1.3" fill="#F5897F"/><rect x="36" y="29.6" width="5.4" height="16.8" rx="2.4" fill="#8A5A12"/>`);
  const book = `<rect x="5" y="55" width="90" height="60" rx="6" fill="${RED}"/><rect x="5" y="55" width="13" height="60" rx="5" fill="${RED2}"/>`
    + line("M26 70 H80 M26 78 H66", "#F5A79E", 3.2) + line("M8 57.5 H92", "#F2867C", 2);
  // One clear cube around the whole Panda: edges, two glass streaks, snow and icicles on the rim.
  const cube = shape("M12,-1 H88 Q96,-1 96,7 V112 H4 V7 Q4,-1 12,-1Z", "#9ADCFA", ' fill-opacity=".2"')
    + line("M5 110 V7 Q5 0 12 0 H88 Q95 0 95 7 V110", "#DDF5FF", 2.6)
    + line("M12 34 L30 9 M12 47 L40 9", "#FFFFFF", 3) + line("M72 74 L88 51", "#FFFFFF", 2.6)
    + shape("M3,4 Q5,-4 14,-3 Q22,-5 30,-3 Q40,-5 50,-3 Q60,-5 70,-3 Q80,-5 88,-3 Q96,-3 97,5 L93,3 L90.4,13 L87,3 L81,3.6 L78.4,9 L75,3 L62,3 L59.6,8 L57,3 L44,3.4 L41,10 L38,3 L22,3 L19,15 L15,3.4 L10,4 L8,9Z", "#FFFFFF");
  const cold = s => s.replaceAll(FUR, "#EAF6FF").replaceAll(MUZZLE, "#D8EEFB").replaceAll(SHADE, "#6FB7DE").replaceAll(BLUSH, "#8EC4EE").replaceAll(INK, "#22334A");

  return {
    // Study time: a glance at the clock with one brow up.
    clock: pose(p, { back: restLeft, front: raised + clock,
      head: face(p, { ...both({ gaze: [2.6, 0.6], lid: 0.2 }), brows: [{ y: 21, arch: 2 }, { y: 18.6, arch: 3.8, inner: 14 }], mouth: "smirk" }) }),
    // Still not studied: cheek on the paw, heavy lids, eyes on the words.
    bored: pose(p, { back: restLeft, headTurn: "rotate(9 50 66)", front: arm("M71 84Q86 78 78 64") + paw(75, 60, -40, 8, 6.6),
      head: face(p, { ...both({ gaze: [-2.6, 2.4], lid: 0.5 }), brows: same({ y: 21, arch: 0.6 }), mouth: "flat" }) }),
    // Keep the streak: the flame is held up, proud and careful.
    keep: pose(p, { back: restLeft, front: raised + flame(74.6, 21, 1.06),
      head: face(p, { ...both({ gaze: [2.7, -0.6], w: 7, h: 8.6 }), brows: same({ y: 19, inner: 12, arch: 3.4 }), mouth: "open" }) }),
    // It is late: paws on the cheeks, wide eyes.
    alarm: pose(p, { back: arm("M31 80Q14 76 20 60") + arm("M69 80Q86 76 80 60"), front: paw(24, 57, 62, 8.4, 6.4) + paw(76, 57, -62, 8.4, 6.4),
      over: drop(8, 26, 1.1, -18) + drop(93, 22, 1.25, 16) + drop(96, 41, 0.8, 24),
      head: face(p, { ...both({ w: 7.8, h: 9.4, pupil: [2.6, 3.3], tilt: 6 }), brows: same({ y: 19, inner: 20, arch: 3 }), mouth: "gasp", cheeks: "" }) }),
    // Do not let it go out: both paws around a small flame.
    protect: pose(p, { back: arm("M31 70Q24 82 36 84") + arm("M69 70Q76 82 64 84"), front: flame(41.8, 62, 0.68, "small") + paw(36.6, 77, 58, 8.4, 6.2) + paw(63.4, 77, -58, 8.4, 6.2),
      over: drop(92, 24, 1, 14),
      head: face(p, { ...both({ gaze: [0, 3.2], lid: 0.2, slope: 1.6, tilt: 20 }), brows: same({ y: 19.8, inner: 24, arch: 2.4 }), mouth: "wobble" }) }),
    // Last chance: the sand is almost gone.
    hourglass: pose(p, { back: restLeft, front: raised + hourglass, over: drop(7, 28, 1.15, -16),
      head: face(p, { ...both({ gaze: [3, 0], w: 7.6, h: 9.2, pupil: [2.9, 3.7], tilt: 8 }), brows: same({ y: 19, inner: 18, arch: 3 }), mouth: "grit" }) }),
    // Please: paws together, the largest eyes.
    plead: pose(p, { headTurn: "rotate(-6 50 66)", back: arm("M31 72Q30 84 45 80") + arm("M69 72Q70 84 55 80"), front: paw(46.4, 75, 68, 8.6, 5.8) + paw(53.6, 75, -68, 8.6, 5.8),
      head: face(p, { ...both({ w: 8, h: 9.6, pupil: [6.2, 7.6], gaze: [-0.6, -0.8], shine: 2, tilt: 18 }), brows: same({ y: 19.2, inner: 26, arch: 2.4 }), mouth: "wobble" }) }),
    // The freeze worked: inside one cube of ice, teeth chattering, the flame still lit.
    iced: pose(p, { place: "translate(7 12) scale(0.86)", over: cube, shadow: false, body: cold(p.body) + flame(39.6, 71, 0.86),
      head: cold(face(p, { ...both({ w: 7.4, h: 9, pupil: [3, 3.9] }), brows: same({ y: 19.4, inner: 16 }), mouth: "grit" })) }),
    // The streak can come back: a plaster on the flame, hope in the eyes.
    mend: pose(p, { back: restLeft, front: raised + flame(74.6, 21, 1.06) + plaster(87.6, 43, -24, 0.9),
      head: face(p, { ...both({ gaze: [2.4, -0.6], w: 7.4, h: 9, pupil: [4.8, 6], shine: 2, tilt: 16 }), brows: same({ y: 19.2, inner: 20, arch: 2.8 }), mouth: "smile" }) }),
    // The streak ended: eyes down on a flame that went out. Quiet, no tears.
    sad: pose(p, { back: restLeft, front: raised + flame(76.4, 27, 0.9, "out") + line("M87 24 q-4 -4 0 -8 t0 -8", "#C6CDD8", 2.2),
      head: at("rotate(-6 50 66)", face(p, { ...both({ gaze: [2.4, 2.6], lid: 0.3, slope: 2.2, tilt: 24 }), brows: same({ y: 19.5, inner: 26, arch: 1.6 }), mouth: "frown" })) }),
    // A week away: asleep until the next lesson.
    sleep: pose(p, { headTurn: "rotate(5 50 66)", back: arm("M31 70Q27 84 42 86") + arm("M69 70Q73 82 59 82"), front: paw(43, 84, 10) + paw(58, 81, -10),
      over: zed(4, 26, 7, "#DDE5FF") + zed(3, 13, 5, "#DDE5FF"),
      head: face(p, { ...both({ closed: "asleep" }), brows: same({ y: 22, arch: 1 }), mouth: "snore", cap: nightcap,
        front: ellipse(42.6, 57.6, 4.6, 4.6, "#BFE9FB", ' fill-opacity=".85"') + ellipse(41.2, 56, 1.2, 1.2, "#FFFFFF") }) }),
    // A week away: tea is ready, the seat is free.
    tea: pose(p, { back: arm("M31 70Q22 78 34 80") + arm("M69 70Q78 78 66 80"), front: cup + paw(35.6, 77, 66, 7.6, 5.8) + paw(64.4, 77, -66, 7.6, 5.8),
      over: steam("#F4F7FF"),
      head: face(p, { ...both({ gaze: [-2.8, 0.8], lid: 0.36, slope: 0.8 }), brows: [{ y: 20.6, arch: 2.4, inner: 8 }, { y: 19, arch: 3.4, inner: 14 }], mouth: "smile" }) }),
    // A month away: still waiting, under an umbrella.
    rain: pose(p, { place: "translate(11 20) scale(0.78)", back: restLeft, front: arm("M69 73Q88 76 88 62") + paw(88, 60, -8), shadow: false,
      behind: umbrella + line("M79.8 18 V72", "#8A5A12", 3), over: rain,
      head: face(p, { ...both({ gaze: [-2.8, -0.4], w: 7.2, h: 8.8, pupil: [4.4, 5.6], shine: 2, tilt: 16 }), brows: same({ y: 19.2, inner: 18, arch: 2.8 }), mouth: "smile" }) }),
    // A month away: a polite knock.
    knock: pose(p, { headTurn: "rotate(-7 50 66)", back: restLeft + arm("M69 74Q90 78 88 58"), front: ellipse(86, 50, 12, 11.2, INK) + line("M78.6 47 q3 -3.4 5.4 0 M84.6 45.6 q3 -3.4 5.4 0.2 M90.4 47 q2.4 -2.6 4.4 0.6", "#7A6F64", 2),
      over: line("M77 31 l-2.6 -6 M87 29 V22 M96 32 l2.4 -6", GOLD, 2.8),
      head: face(p, { ...both({ gaze: [1.4, 0.4], w: 7.2, h: 8.8 }), brows: [{ y: 19.6, arch: 3.4, inner: 12 }, { y: 18.6, arch: 3.8, inner: 15 }], mouth: "o" }) }),
    // A season away: looking for you.
    spyglass: pose(p, { place: "translate(6 0)", back: "", front: arm("M31 74Q8 74 13 52") + paw(14, 49, 80, 7.4, 6) + restRight,
      head: face(p, { left: { gaze: [-1, 0] }, right: { closed: "happy" }, brows: [{ y: 19, arch: 3.6, inner: 13 }, { y: 21, arch: 2 }], mouth: "open", front: spyglass }) }),
    // A season away: two eyes over the HSK book.
    peek: pose(p, { place: "translate(0 8)", back: "", front: "", shadow: false, over: book + paw(24, 56, 0, 8, 6.4) + paw(76, 56, 0, 8, 6.4),
      head: face(p, { ...both({ w: 7.4, h: 9, gaze: [-1.8, 0.8], pupil: [4, 5.2] }), brows: same({ y: 19, inner: 13, arch: 3.4 }), mouth: "smile" }) }),
  };
}

/**
 * Launcher faces, 108x108 with the visible 72 in the middle. The head fills
 * the icon from side to side, the ears keep the Panda's outline inside a round
 * mask, and the face carries the state alone: no small badge has to be read.
 * Grounds and tints are separate drawables.
 */
export function presenceIcons(H) {
  const p = parts(H);
  const icon = (expression, recolour = s => s, over = "", cap = "") => '<svg viewBox="0 0 108 108">'
    + at("translate(54 61) scale(1.03) translate(-50 -40)", recolour(face(p, expression)) + cap) + over + "</svg>";
  const recolour = (fur, muzzle, shade, blush, ink, white) => s => s.replaceAll("#FFFFFF", white).replaceAll(FUR, fur).replaceAll(MUZZLE, muzzle)
    .replaceAll(SHADE, shade).replaceAll(BLUSH, blush).replaceAll(INK, ink);
  return {
    // One brow up, eyes to the side: "well, shall we?"
    iconwaiting: icon({ ...both({ gaze: [3, 0.4], lid: 0.2 }), brows: [{ y: 21.4, arch: 1.6 }, { y: 18.6, arch: 4, inner: 14 }], mouth: "smirk" }),
    // Heavy lids, straight mouth: the day is running out.
    iconevening: icon({ ...both({ gaze: [0, 2.6], lid: 0.52 }), brows: same({ y: 21.4, arch: 0.4 }), mouth: "flat" }),
    // Wide eyes, small pupils, clenched teeth.
    iconatrisk: icon({ ...both({ w: 8, h: 9.8, pupil: [2.6, 3.3], tilt: 6 }), brows: same({ y: 19.2, inner: 24, arch: 2.6 }), mouth: "grit", cheeks: "" }, recolour("#FFE9E2", "#FFD3C4", "#D98A74", "#F08A8A", "#2A1114", "#FFFFFF"), drop(83, 46, 1, 12)),
    // Frozen over, teeth chattering.
    iconfrozen: icon({ ...both({ w: 7.6, h: 9, pupil: [3, 3.9] }), brows: same({ y: 22.4, inner: 14, arch: 1 }), mouth: "grit" },
      recolour("#CDEBFB", "#B4DDF4", "#5FA9D6", "#7DB6E6", "#1D3A5C", "#F4FBFF"), shape("M12,12 H96 V24 L92,23 L88,37 L83,25 L76,26 L72.6,33 L69,25 L60,24 L56.6,30 L53,24 L44,25 L40,36 L35.6,25 L29,26 L25,40 L20,24 L12,25Z", "#EFFAFF")
      + line("M24 86 L36 72 M31 90 L38 82", "#FFFFFF", 2.6) + line("M75 62 L85 50", "#FFFFFF", 2.4)),
    // Large hopeful eyes and a plaster: it can be mended.
    iconrepair: icon({ ...both({ w: 8.2, h: 9.8, pupil: [6.4, 7.8], gaze: [0, -0.6], shine: 2, tilt: 18 }), brows: same({ y: 19.8, inner: 26, arch: 2.2 }), mouth: "wobble" },
      s => s, "", plaster(50, 13.6, -10, 0.95)),
    // Asleep.
    iconasleep: icon({ ...both({ closed: "asleep" }), brows: same({ y: 21, arch: 1 }), mouth: "snore" },
      recolour("#D9DEF7", "#C9D0F0", "#7F8BC9", "#A9A6DD", "#1F2447", "#FFFFFF"), zed(55.5, 20.5, 8, "#FFFFFF") + zed(46.5, 24, 5, "#FFFFFF")),
    // The colour is gone; a long look upwards.
    iconfaded: icon({ ...both({ w: 7.6, h: 9.2, pupil: [4.6, 5.8], gaze: [-1.8, -2], shine: 1, tilt: 20 }), brows: same({ y: 19.4, inner: 24, arch: 2 }), mouth: "frown" },
      recolour("#D8D8D8", "#C4C4C4", "#6E6E6E", "#A8A8A8", "#1E1E1E", "#F7F7F7")),
    // Lights out; only the eyes are looking for you.
    iconpeeking: icon({ ...both({ w: 7.8, h: 9.4, pupil: [3.6, 4.6], gaze: [-2.8, 0.4] }), brows: [{ y: 19.6, arch: 3.2, inner: 12 }, { y: 18.8, arch: 3.6, inner: 15 }], mouth: "smile" },
      recolour("#1E2740", "#26304C", "#121828", "#2B3350", "#080B14", "#FFF6CF")),
  };
}
