// The twenty widget scenes the owner approved on 2026-12-23 (openspec
// course-reminder-optin; 200 x 200, no text and no number inside).
//
// The Panda is not redrawn: ears, head, muzzle, body and feet are cut out of
// the canonical character pack, as in panda_presence_art.mjs. This file adds
// the expression, the pose and everything around it. The Panda never cries,
// scolds or threatens.
//
// scripts/sync_panda_pose_drawables.mjs turns a scene into a VectorDrawable, so
// gradients are given in the shape's own coordinates and nothing is clipped:
// the widget rounds its corners itself.

const INK = "#29241F", FUR = "#FFFDF7", MUZZLE = "#FFF2D9", BLUSH = "#F2B4BC", LIP = "#9A4036", TONGUE = "#F49B91";
const RED = "#E04A40", RED2 = "#B23530";

// Short names, since a scene is one long sum of shapes:
// E ellipse, L line, D filled path, T transformed group.
const E = (cx, cy, rx, ry, fill, more = "") => `<ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" fill="${fill}"${more}/>`;
const L = (d, colour, width, more = "") =>
  `<path d="${d}" fill="none" stroke="${colour}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round"${more}/>`;
const D = (d, fill, more = "") => `<path d="${d}" fill="${fill}"${more}/>`;
const T = (transform, inner) => `<g transform="${transform}">${inner}</g>`;

// The app's own streak flame (100 x 118): body and core.
const FLAME = "M50 108C27 108 12 92 12 70C12 55 19 43 26 33C28 30 32 31 33 34L36 42C39 29 46 18 55 9C57 7 60 7 62 9C76 24 88 44 88 70C88 92 73 108 50 108Z";
const CORE = "M50 97C40 97 34 90 34 82C34 73 42 65 48 59C49 58 51 58 52 59C58 65 66 73 66 82C66 90 60 97 50 97Z";
const HEART = "M0 5.4C-6.6 .8 -7.6 -2.6 -6.6 -4.8C-5.4 -7.4 -1.8 -7.2 0 -4.4C1.8 -7.2 5.4 -7.4 6.6 -4.8C7.6 -2.6 6.6 .8 0 5.4Z";
const STAR = "M0 -6C.8 -1.6 1.6 -.8 6 0C1.6 .8 .8 1.6 0 6C-.8 1.6 -1.6 .8 -6 0C-1.6 -.8 -.8 -1.6 0 -6Z";

/** The pack's own parts, cut from one guide pose. The eye patches are drawn again with the expression. */
function parts(H) {
  const svg = H.pandaWardrobe("guide", "read");
  const cut = (from, to) => {
    const start = svg.indexOf(from), end = svg.indexOf(to, start + from.length);
    if (start < 0 || end < 0) throw new Error("Pack layout changed near " + from);
    return svg.slice(start, end);
  };
  const patches = svg.match(/<ellipse cx="(?:38|62)" cy="38" rx="9" ry="12"[^>]*\/>/g) || [];
  if (patches.length !== 2) throw new Error("Pack eye patches changed");
  return {
    body: cut('<g class="hp-feet">', '<g class="hp-head">'),
    head: cut('<g class="hp-ears">', '<g class="pd-open-eyes">').replace(patches[0], "").replace(patches[1], ""),
    muzzle: cut('<ellipse cx="50" cy="53"', '<g class="hp-jaw">'),
  };
}

/** The small flame beside the number; the number itself is text, so it is not in a picture. */
export const counterFlame = () =>
  `<svg viewBox="0 0 100 118" xmlns="http://www.w3.org/2000/svg">${D(FLAME, "#FF9A1F") + D(CORE, "#FFF0A6")}</svg>`;

/** Scene number -> a function that draws it. */
export function widgetScenes(H) {
const P = parts(H);
let uid = 0;
const defs = [];
const stops = list => list.map(([o, c, a = 1]) => `<stop offset="${o}" stop-color="${c}" stop-opacity="${a}"/>`).join("");
/** A vertical gradient from y1 to y2. */
const lin = (list, y1, y2) => {
  const id = "g" + (++uid);
  defs.push(`<linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="0" y1="${y1}" x2="0" y2="${y2}">${stops(list)}</linearGradient>`);
  return `url(#${id})`;
};
const rad = (list, cx, cy, r) => {
  const id = "g" + (++uid);
  defs.push(`<radialGradient id="${id}" gradientUnits="userSpaceOnUse" cx="${cx}" cy="${cy}" r="${r}">${stops(list)}</radialGradient>`);
  return `url(#${id})`;
};
const glow = (x, y, r, c, a) => E(x, y, r, r, rad([[0, c, a], [.55, c, a * .45], [1, c, 0]], x, y, r));
/** A flame with its base centre at x,y and the given height. */
const flame = (x, y, h, { r = 0 } = {}) => T(`translate(${x} ${y}) rotate(${r}) scale(${h / 101}) translate(-50 -108)`,
  D(FLAME, lin([[0, "#FFC02E"], [1, "#FF7A12"]], 7.5, 108)) + D(CORE, "#FFF0A6"));
const heart = (x, y, s, c, r = 0) => T(`translate(${x} ${y}) rotate(${r}) scale(${s})`, D(HEART, c) + E(-3.2, -3.4, 1.3, 1, "#fff", ' opacity=".7"'));
const star = (x, y, s, c = "#fff", o = 1) => T(`translate(${x} ${y}) scale(${s})`, D(STAR, c, ` opacity="${o}"`));

/**
 * One eye. `gaze` moves the pupil, `lid` (0..1) lowers the upper lid, `kind`
 * puts a heart, a flame or a deep iris into it.
 */
function eye(x, { w = 6.6, h = 8, pupil = [3.7, 4.8], gaze = [0, 0], lid = 0, shine = 1, closed = "", tilt = 12, kind = "" } = {}) {
  const side = x < 50 ? -1 : 1, y = 38;
  let o = E(x, y, 10.8, 13.8, INK, ` transform="rotate(${side * tilt} ${x} ${y})"`);
  if (closed) return o + L(`M${x - 6} ${y + (closed === "happy" ? 2 : -1)} q6 ${closed === "happy" ? -7 : 5.4} 12 0`, "#fff", 3);
  o += E(x, y, w, h, "#fff");
  if (kind === "heart") return o + T(`translate(${x} ${y + .6}) scale(.98)`, D(HEART, "#E8425A") + E(-3, -3.2, 1.4, 1.1, "#fff", ' opacity=".85"'));
  if (kind === "flame") return o + flame(x, y + h * .74, h * 1.36);
  const px = x + gaze[0], py = y + gaze[1];
  o += E(px, py, pupil[0], pupil[1], INK);
  if (kind === "deep") o += E(px, py + pupil[1] * .34, pupil[0] * .74, pupil[1] * .56, "#4A5FD0") + E(px, py + pupil[1] * .52, pupil[0] * .46, pupil[1] * .3, "#8FB2FF");
  if (shine) o += E(px - pupil[0] * .34, py - pupil[1] * .42, pupil[0] * .36, pupil[0] * .36, "#fff");
  if (shine > 1) o += E(px + pupil[0] * .4, py + pupil[1] * .4, pupil[0] * .2, pupil[0] * .2, "#fff");
  if (shine > 2) o += star(px + pupil[0] * .34, py - pupil[1] * .12, .36);
  if (lid > 0) {
    // The lid is a cap of the eye, a little wider than the white.
    const W = w + .7, HH = h + .7, edge = y - h + 2 * h * lid, dx = W * Math.sqrt(Math.max(0, 1 - ((edge - y) / HH) ** 2));
    o += D(`M${x - dx} ${edge} A${W} ${HH} 0 ${edge > y ? 1 : 0} 1 ${x + dx} ${edge}Z`, INK) + L(`M${x - dx + .6} ${edge} H${x + dx - .6}`, INK, 1.6);
  }
  return o;
}
const brow = (x, { y = 19, inner = 0, arch = 3 } = {}) =>
  T(`rotate(${(x < 50 ? -1 : 1) * inner} ${x} ${y})`, L(`M${x - 5.5} ${y} q5.5 ${-arch} 11 0`, INK, 3.1));
const MOUTH = {
  smile: L("M43.5 57 q6.5 5.6 13 0", INK, 2.6), smirk: L("M44.5 58.6 q6.5 2.6 12 -2.6", INK, 2.6), calm: L("M45.5 57.6 q4.5 3 9 0", INK, 2.5),
  o: E(50, 59.4, 3.6, 4, LIP),
  open: D("M42.5 55.5 Q50 58 57.5 55.5 Q56.8 64.6 50 64.6 Q43.2 64.6 42.5 55.5Z", LIP) + E(50, 62.4, 3.6, 1.9, TONGUE),
  wide: D("M40.5 54.8 Q50 57.6 59.5 54.8 Q59 68 50 68 Q41 68 40.5 54.8Z", LIP) + E(50, 64.6, 4.8, 2.6, TONGUE),
};
const cheeks = k => E(30, 50, 5 * k, 3.4 * k, BLUSH) + E(70, 50, 5 * k, 3.4 * k, BLUSH);
/** e, l, r: both eyes, or one; b, bl, br: brows; m: mouth. */
const face = ({ e = {}, l, r, b = {}, bl, br, m = "smile", cheek = 1, front = "", cap = "" } = {}) =>
  P.head + eye(38, l || e) + eye(62, r || e) + brow(38, bl || b) + brow(62, br || b) + P.muzzle + MOUTH[m] + cheeks(cheek) + cap + front;
const head = (x, y, s, o = {}, r = 0) => T(`translate(${x} ${y}) rotate(${r}) scale(${s}) translate(-50 -40)`, face(o));
/** The whole canonical figure; x,y is the point between the feet, hr turns the head. */
const figure = (x, y, s, o = {}, { r = 0, hr = 0, back = "", front = "" } = {}) =>
  T(`translate(${x} ${y}) rotate(${r}) scale(${s}) translate(-50 -104)`, back + P.body + (hr ? T(`rotate(${hr} 50 66)`, face(o)) : face(o)) + front);
const arm = d => L(d, INK, 10);
const paw = (x, y, r = 0, rx = 7, ry = 5.8) => E(x, y, rx, ry, INK, ` transform="rotate(${r} ${x} ${y})"`);
const shadow = (x, y, rx, ry = 5, o = .2) => E(x, y, rx, ry, "#0B0F18", ` opacity="${o}"`);
/** An arm or a leg of the flame. */
const limb = (d, w = 7) => L(d, "#FF8A1A", w);
const steam = (x, y, s = 1, c = "#fff", o = .75) => T(`translate(${x} ${y}) scale(${s})`, L("M0 0 q-6 -7 0 -14 t0 -14", c, 3.4, ` opacity="${o}"`));
const crystal = (x, y, s, r) => T(`translate(${x} ${y}) rotate(${r}) scale(${s})`,
  D("M0 -20 L9 -8 L7 14 L-7 14 L-9 -8Z", "#6CC3EE") + D("M0 -20 L-9 -8 L-7 14 L-1 14 L-1 -6Z", "#D9F4FF") + D("M0 -20 L9 -8 L-1 -6 L-9 -8Z", "#F2FBFF"));

const scenes = {};
const scene = (n, [from, to], body) => {
  scenes[n] = () => {
    uid = 0;
    defs.length = 0;
    const sky = lin([[0, from], [1, to]], 0, 200), drawn = body();
    return `<svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg"><defs>${defs.join("")}</defs>` +
      `<rect width="200" height="200" fill="${sky}"/>${drawn}</svg>`;
  };
};
// 1 — a morning lesson: very close, the flame in both eyes.
scene(1,["#17566B","#F2A65A"],()=>T("translate(100 214) scale(1 .5)",E(0,0,120,120,rad([[0,"#FFE08A",.9],[1,"#FFE08A",0]],0,0,120)))+head(100,146,2.62,{e:{w:7.8,h:9.4,kind:"flame",tilt:9},b:{y:18.6,inner:16,arch:3.4},m:"o",cheek:1.1}));
// 2 — an evening lesson: one blanket for two.
scene(2,["#1B2A6B","#3E55B8"],()=>[[30,34,.5],[62,20,.34],[150,26,.45],[176,50,.3]].map(a=>star(...a,"#FFE9A8",.9)).join("")
 +D("M8 92 Q4 78 18 80 Q60 88 100 82 Q142 88 182 80 Q197 78 192 92 Q186 132 194 168 H6 Q14 132 8 92Z","#8EA3F2")+D("M18 92 Q100 100 182 92 L186 168 H14Z","#A9BAFA",' opacity=".55"')
 +glow(140,136,50,"#FFC24A",.6)+flame(142,164,70,{r:6})+L("M130 136 q4 3 8 0 M146 137 q4 3 8 0","#9A4A10",2.6)
 +head(72,124,1.16,{e:{lid:.46,gaze:[2.6,1.4]},b:{y:21,arch:1.4,inner:8},m:"calm"},-7)
 +D("M-4 162 Q30 146 66 156 Q100 164 136 154 Q172 146 206 160 V204 H-4Z","#E04A40")+D("M-4 162 Q30 146 66 156 Q100 164 136 154 Q172 146 206 160 V170 Q172 157 136 165 Q100 175 66 167 Q30 157 -4 173Z","#FFF3E0")
 +paw(54,160,0,9,7)+paw(92,163,0,9,7));
// 3 — back after a freeze: thawing beside the fire.
scene(3,["#21408F","#4C86C9"],()=>glow(146,138,62,"#FFB52E",.75)+shadow(146,180,30,5)+flame(146,176,72)
 +L("M126 178 L166 170 M128 170 L164 180","#8A5230",9)+E(126,178,4.4,4.6,"#D9A066")+E(166,170,4.4,4.6,"#D9A066")
 +shadow(66,186,46,6)+figure(66,190,.98,{e:{lid:.5,gaze:[3,.6]},b:{y:21,arch:1.6,inner:10},m:"calm"},{hr:5})
 +D("M22 186 L18 154 L30 136 L46 142 L62 134 L84 142 L102 136 L114 158 L108 186 Q64 194 22 186Z","#BFEAFF",' fill-opacity=".72"')+D("M30 136 L46 142 L40 184 L22 186 L18 154Z","#fff",' fill-opacity=".5"')+D("M84 142 L102 136 L114 158 L96 168Z","#fff",' fill-opacity=".45"')
 +L("M54 150 L48 172 M64 148 L60 162","#fff",3)+D("M116 184 q10 -5 14 2 q-8 5 -16 3Z M8 186 q8 -5 14 1 q-6 4 -14 -1Z","#BFEAFF")
 );
// 4 — best friends walk hand in hand.
scene(4,["#7A2F6B","#C95A86"],()=>shadow(68,186,30,4)+shadow(146,186,24,4)+glow(144,128,54,"#FFC24A",.5)
 +limb("M134 160 Q128 176 134 184 M154 160 Q166 170 162 184")+limb("M134 184 h-7 M162 184 h8")+flame(144,168,82,{r:4})
 +limb("M124 134 Q112 150 102 150",7.5)+limb("M168 132 Q182 136 184 122",7)
 +figure(66,186,1.0,{e:{w:7.2,h:8.8,gaze:[2.6,-.6],shine:2},b:{y:19,inner:10,arch:3.6},m:"open"},{r:-6,hr:4,back:arm("M31 72Q17 70 15 58")+paw(14,56,-60)+arm("M69 72Q82 74 85 66")})+paw(101,150,20,8,6.6));
// 5 — one strong arm, thumb up, the flame on its tip.
scene(5,["#A3271F","#F07A3C"],()=>glow(160,92,34,"#FFD45C",.8)
 +D("M20 204 Q22 146 66 142 Q104 140 118 160 Q126 190 122 204Z",INK)+T("translate(70 176) scale(1.3 1.05)",E(0,6,30,30,FUR,` stroke="${INK}" stroke-width="3"`))
 +D("M96 154 Q112 134 128 148 Q136 156 140 146 L144 124 Q160 118 170 130 Q172 162 152 184 Q130 200 104 190Z",INK)+L("M110 152 Q120 143 130 153 M124 178 Q140 172 148 158","#6A5F55",3)
 +E(158,130,17,14,INK)+L("M154 122 Q152 108 157 101",INK,11)+L("M148 130 q9 -4 18 0 M149 137 q9 -4 17 0","#6A5F55",2.6)+flame(157,100,30)
 +T("translate(74 150)",D("M-30 -6 Q0 10 30 -6 L27 8 Q0 20 -27 8Z",RED))+head(72,110,1.28,{e:{lid:.34,gaze:[2.8,-.2],h:7.6},b:{y:22,arch:1.2,inner:-7},m:"smirk"},-3));
// 6 — proud among ice crystals.
scene(6,["#2A3FA0","#6FA8E8"],()=>glow(100,130,84,"#BFE6FF",.55)+crystal(40,130,1.5,-30)+crystal(160,130,1.5,30)+crystal(26,164,1.25,-52)+crystal(174,164,1.25,52)+crystal(62,102,1.1,-14)+crystal(138,102,1.1,14)
 +figure(100,192,1.14,{e:{lid:.3,gaze:[0,-1.4],shine:2},b:{y:18.4,arch:4,inner:5},m:"smirk",cheek:1},{back:arm("M31 72Q14 74 22 88")+arm("M69 72Q86 74 78 88"),front:paw(28,89,30)+paw(72,89,-30)})
 +crystal(72,182,.8,-16)+crystal(128,182,.8,16)+crystal(100,184,.72,0)+[[52,86,.9],[150,82,.8],[176,108,.6],[24,104,.6]].map(a=>star(...a)).join(""));
// 7 — the welder's mask, the flame in its window.
scene(7,["#5B2148","#E0703A"],()=>glow(100,150,96,"#FF9A3D",.5)+E(52,92,21,21,INK)+E(148,92,21,21,INK)+E(52,94,9,9,"#4A423B")+E(148,94,9,9,"#4A423B")
 +D("M30 204 Q32 176 62 172 H138 Q168 176 170 204Z",INK)+D("M62 176 Q100 192 138 176 L132 192 Q100 204 68 192Z",RED)
 +E(38,136,9,15,"#8E2A25")+E(162,136,9,15,"#8E2A25")+D("M42 126 Q42 78 100 78 Q158 78 158 126 V150 Q158 186 100 188 Q42 186 42 150Z",lin([[0,"#E9584C"],[1,"#A92E29"]],78,188))+D("M50 122 Q52 86 100 85 Q70 92 62 122 Q58 150 64 168 Q50 160 50 146Z","#fff",' opacity=".22"')
 +`<rect x="58" y="108" width="84" height="46" rx="12" fill="#FFE0B0"/><rect x="63" y="113" width="74" height="36" rx="8" fill="#241A28"/>`+glow(100,133,24,"#FFB13C",.9)+flame(100,148,31)+D("M72 113 h12 l-14 36 h-7 v-12Z","#fff",' opacity=".28"')
 +E(74,171,2.6,2.6,"#FFD9A0")+E(100,174,2.6,2.6,"#FFD9A0")+E(126,171,2.6,2.6,"#FFD9A0"));
// 8 — on its side, hugging the flame.
scene(8,["#14666B","#4FB39A"],()=>shadow(100,188,86,7)+D("M20 184 Q8 140 52 128 Q100 116 130 148 Q146 170 138 186 Q80 194 20 184Z",FUR,` stroke="${INK}" stroke-width="4"`)+E(74,166,34,17,MUZZLE)
 +E(24,176,13,10,INK)+E(44,182,13,9,INK)+L("M66 150 Q74 168 96 172",RED,11)+L("M70 160 l-9 11",RED2,8)+glow(152,138,52,"#FFC24A",.6)+flame(150,186,84,{r:4})
 +head(98,130,1.18,{e:{closed:"happy"},b:{y:18.6,arch:3.6},m:"smile",cheek:1.3},17)+L("M104 172 Q124 181 142 171",INK,13)+E(148,167,10,8,INK,' transform="rotate(-20 148 167)"'));
// 9 — on the swing, the flame pushes.
scene(9,["#5B3FB0","#A274E0"],()=>L("M70 -4 L42 168 M128 -4 L112 178","#F6E3B4",4)+glow(156,150,50,"#FFC24A",.55)+flame(160,196,78,{r:-8})+limb("M144 160 Q128 154 120 160",8)+limb("M172 166 Q184 158 186 146",7)
 +T("rotate(8 78 172)",`<rect x="30" y="168" width="96" height="11" rx="5" fill="#B5702F"/><rect x="30" y="168" width="96" height="4" rx="2" fill="#E0A05A"/>`)
 +figure(78,180,.98,{e:{closed:"happy"},b:{y:18.4,arch:4},m:"wide",cheek:1.2},{r:-9,hr:-5,back:arm("M31 72Q14 66 13 48")+arm("M69 72Q84 66 88 52"),front:paw(13,48,0)+paw(88,51,0)})+L("M22 100 q-8 12 -8 26 M12 92 q-10 14 -9 32","#fff",3,' opacity=".6"'));
// 10 — calm in the pan.
scene(10,["#7B2C6E","#D9577A"],()=>steam(40,96,1.3)+steam(146,92,1.3)+steam(24,114,.9)+steam(168,110,.9)+glow(92,196,70,"#FFB03A",.7)+flame(56,206,40)+flame(92,208,48)+flame(128,206,40)
 +head(92,106,1.2,{e:{lid:.56,gaze:[0,1.6]},b:{y:21,arch:2},m:"calm",cheek:1.2})+D("M58 142 Q92 126 126 142 L130 158 H54Z",FUR,` stroke="${INK}" stroke-width="3.4"`)+D("M66 136 Q92 146 118 136 L116 145 Q92 154 68 145Z",RED)
 +L("M154 162 L196 154","#3A2B2B",10)+L("M158 159 L194 152","#7A6262",3)+D("M18 148 H166 Q162 182 128 184 H56 Q22 182 18 148Z",lin([[0,"#6B4A4A"],[1,"#2E2222"]],148,184))+L("M20 149 H164","#B08A80",4)
 +paw(54,148,0,11,8)+paw(130,148,0,11,8)+L("M34 160 q6 12 18 16","#C9A39A",3.4));
// 11 — warm and dozy, leaning on the flame.
scene(11,["#6A2F8E","#C76BB0"],()=>glow(142,140,60,"#FFC24A",.65)+D("M8 206 Q6 146 56 138 Q104 134 120 170 V206Z",FUR,` stroke="${INK}" stroke-width="4"`)+flame(144,206,100,{r:2})+L("M46 158 Q66 176 100 168",RED,13)+L("M52 166 l-8 14",RED2,9)
 +head(82,122,1.34,{e:{closed:"asleep"},b:{y:21.4,arch:1.6},m:"smile",cheek:1.5},13)+L("M32 178 Q74 200 124 182",INK,17)+E(132,179,13,10,INK,' transform="rotate(-14 132 179)"')+steam(134,92,.95,"#fff",.8)+steam(150,96,.7,"#fff",.6));
// 12 — off it goes with a tail of fire.
scene(12,["#2B2E8C","#7B4FC4"],()=>glow(132,112,66,"#FFB52E",.6)+T("translate(74 152) rotate(66) scale(1.1 1.12)",flame(0,18,122)) 
 +L("M168 52 l10 -5 M146 44 l8 -4 M186 78 l8 -4 M170 146 l14 -7 M146 166 l12 -6","#FFD98A",4)
 +figure(84,184,1.04,{e:{w:7.8,h:9.4,pupil:[3.4,4.4],gaze:[-2.6,-.4],shine:2},b:{y:17.8,inner:14,arch:3.4},m:"wide"},{r:-24,hr:-6,back:arm("M31 72Q12 66 8 50")+arm("M69 72Q84 80 80 92"),front:paw(7,48,-60)+paw(79,93,60)}));
// 13 — the bodybuilder's pose.
scene(13,["#2A1F7A","#6A4BD0"],()=>glow(100,130,90,"#B79BFF",.5)+shadow(100,190,44,5)
 +D("M62 134 Q34 146 20 128 Q8 112 24 96 Q34 88 42 96 Q36 108 42 114 Q60 104 74 124Z",INK)+D("M138 134 Q166 146 180 128 Q192 112 176 96 Q166 88 158 96 Q164 108 158 114 Q140 104 126 124Z",INK)
 +E(33,92,12,11,INK)+E(167,92,12,11,INK)+L("M28 124 q8 8 20 4 M172 124 q-8 8 -20 4","#6A5F55",3)
 +E(84,186,14,8,INK)+E(116,186,14,8,INK)+D("M58 128 Q66 118 100 118 Q134 118 142 128 Q144 158 124 182 Q100 190 76 182 Q56 158 58 128Z",FUR,` stroke="${INK}" stroke-width="4"`)
 +L("M100 134 V170 M78 144 q11 8 21 0 M101 144 q11 8 21 0 M84 158 q8 5 15 0 M101 158 q8 5 15 0","#D9BE94",3.4)+D("M72 122 Q100 136 128 122 L125 132 Q100 144 75 132Z",RED)
 +head(100,96,1.02,{e:{lid:.3,gaze:[-2,0]},l:{lid:.3,gaze:[2.4,0]},r:{lid:.3,gaze:[2.4,0]},bl:{y:20.6,arch:1.8,inner:-4},br:{y:18,arch:3.8,inner:4},m:"smirk"})
 +[[24,62,.9],[178,58,1],[190,150,.7],[14,160,.8],[56,70,.5],[146,72,.5]].map(a=>star(...a,"#FFE9A8")).join(""));
// 14 — hearts and red flowers.
const rose=(x,y,s,c="#E8425A",d="#B32440")=>T(`translate(${x} ${y}) scale(${s})`,[0,72,144,216,288].map(a=>T(`rotate(${a})`,E(0,-10,9.5,10,c))).join("")+E(0,0,10,10,d)+L("M-5 1 q5 -8 9 -2 q2 6 -5 5 q-4 -1 -2 -4","#FF9AA8",2.2));
const leaf=(x,y,s,r)=>T(`translate(${x} ${y}) rotate(${r}) scale(${s})`,D("M0 0 Q12 -12 26 0 Q12 12 0 0Z","#3F9B63")+L("M3 0 H22","#9FD8B0",1.6));
scene(14,["#C23A74","#F7A6BE"],()=>leaf(26,120,1.3,200)+leaf(150,74,1.3,-40)+leaf(20,164,1.2,170)+rose(44,118,1.25)+rose(76,92,1.2,"#F0607A","#C23350")+rose(114,82,1.15)+rose(34,154,1.15,"#F0607A","#C23350")+rose(150,98,.95)
 +D("M56 206 Q58 172 112 170 Q166 172 170 206Z",FUR,` stroke="${INK}" stroke-width="4"`)+D("M80 172 Q114 188 148 172 L144 184 Q114 198 84 184Z",RED)
 +head(114,136,1.44,{e:{w:7.8,h:9.2,kind:"heart",tilt:9},b:{y:18.4,inner:14,arch:3.6},m:"smile",cheek:1.5},7)+heart(28,86,1.1,"#fff",-14)+heart(176,72,.9,"#fff",12));
// 15 — very big, very round.
scene(15,["#F6B62A","#FFE07A"],()=>glow(100,120,100,"#FFF6CC",.7)+shadow(100,190,76,7,.22)+E(30,150,13,22,INK,' transform="rotate(26 30 150)"')+E(170,150,13,22,INK,' transform="rotate(-26 170 150)"')
 +E(100,148,72,42,FUR,` stroke="${INK}" stroke-width="4"`)+E(100,162,42,22,MUZZLE)+E(56,184,18,10,INK)+E(144,184,18,10,INK)+E(56,182,8,4.4,"#6A5F55")+E(144,182,8,4.4,"#6A5F55")+D("M66 112 Q100 128 134 112 L130 123 Q100 138 70 123Z",RED)
 +head(100,90,.98,{e:{closed:"happy"},b:{y:18.6,arch:3.6},m:"open",cheek:1.3})+[[26,82,1.2],[172,74,1.3],[44,52,.8],[154,44,.7],[186,112,.8],[14,118,.7]].map(a=>star(...a)).join(""));
// 16 — a small halo.
scene(16,["#1F7F86","#8FD8C8"],()=>glow(100,84,60,"#FFF3B0",.45)+D("M46 206 Q48 170 100 168 Q152 170 154 206Z",FUR,` stroke="${INK}" stroke-width="4"`)+D("M64 166 Q100 180 136 166 L132 177 Q100 190 68 177Z",RED)
 +E(100,64,30,8.4,"none",' stroke="#FFD94F" stroke-width="6"')+E(100,63,30,8.4,"none",' stroke="#FFF6C8" stroke-width="2"')
 +head(100,126,1.4,{e:{w:8,h:9.8,pupil:[6.2,7.8],gaze:[0,-.6],shine:3,kind:"deep",tilt:16},b:{y:18.2,inner:20,arch:3},m:"smile",cheek:1.4})+L("M58 204 Q66 190 88 190 M142 204 Q134 190 112 190",INK,14)+paw(93,187,62,12,9)+paw(107,187,-62,12,9)
 +[[30,96,1],[172,92,1.1],[22,146,.7],[180,142,.8]].map(a=>star(...a)).join(""));
// 17 — in love with the streak.
scene(17,["#D2549B","#FBC1D6"],()=>D("M52 206 Q54 172 100 170 Q146 172 148 206Z",FUR,` stroke="${INK}" stroke-width="4"`)+L("M52 196 Q34 178 52 160 M148 196 Q166 178 148 160",INK,17)
 +head(100,128,1.44,{e:{w:7.8,h:9.2,kind:"heart",tilt:9},b:{y:18,inner:16,arch:3.6},m:"open",cheek:1.6},-5)+paw(60,152,52,13,10)+paw(142,150,-52,13,10)
 +heart(28,92,1.6,"#FF5C7E",-16)+heart(170,82,1.8,"#FF5C7E",14)+heart(180,126,1,"#fff",8)+heart(18,136,.9,"#fff",-10));
// 18 — amazed, close.
scene(18,["#3F7FD6","#BFE3FF"],()=>E(100,206,130,40,"#fff",' opacity=".5"')+head(100,152,2.06,{e:{w:8.8,h:10.8,pupil:[7,8.8],gaze:[0,-.4],shine:3,kind:"deep",tilt:10},b:{y:16.8,inner:14,arch:4},m:"wide",cheek:1.5})
 +L("M28 158 l8 -7 M36 166 l8 -7 M156 159 l8 7 M164 151 l8 7","#E88A9A",3)+[[24,86,1.1],[178,84,1.2],[52,68,.7],[150,64,.8]].map(a=>star(...a)).join(""));
// 19 — a rest after the lesson: towel and cucumber.
const cucumber=x=>E(x,38,11.6,11.6,"#3F8F4A")+E(x,38,9.4,9.4,"#D9F2B4")+[0,60,120,180,240,300].map(a=>T(`rotate(${a} ${x} 38)`,E(x,33,1.2,2.3,"#8CC46A"))).join("");
scene(19,["#12608A","#7CCBE0"],()=>D("M42 206 Q44 172 100 170 Q156 172 158 206Z",FUR,` stroke="${INK}" stroke-width="4"`)
 +head(100,132,1.42,{e:{closed:"asleep"},b:{y:99},m:"calm",cheek:1.4,front:cucumber(38)+cucumber(62),
   cap:D("M22 30 Q18 6 34 -2 Q40 -14 56 -10 Q74 -10 74 2 Q82 12 78 30 Q68 20 50 19 Q32 20 22 30Z","#fff",` stroke="${INK}" stroke-width="2.4"`)+D("M34 -2 Q44 8 62 4 Q70 2 74 3 Q74 -10 56 -10 Q40 -14 34 -2Z","#CFEBF5")+L("M27 25 Q50 12 74 25","#BFE1EE",2.4)+E(25,13,11.6,11.6,INK)+E(75,13,11.6,11.6,INK)})
 +steam(34,112,1)+steam(168,112,1)+[[26,74,1],[176,72,.9],[186,150,.6],[14,152,.6]].map(a=>star(...a)).join(""));
// 20 — over the clouds and a rainbow.
const cloud=(x,y,s,o=1)=>T(`translate(${x} ${y}) scale(${s})`,`<g opacity="${o}">`+E(-22,4,18,14,"#fff")+E(0,-6,22,20,"#fff")+E(24,4,19,14,"#fff")+`<rect x="-38" y="4" width="78" height="15" rx="7.5" fill="#fff"/></g>`);
scene(20,["#4038A8","#6FC4EE"],()=>["#E04A40","#F5A03A","#FFE07A","#5FC08A","#5B8DEF"].map((c,i)=>L(`M${-6+i*7} 206 A${106-i*7} ${98-i*7} 0 0 1 ${206-i*7} 206`,c,7.4)).join("")
 +figure(100,176,.98,{e:{w:7.8,h:9.4,pupil:[5.8,7.2],gaze:[0,-1],shine:3,kind:"deep"},b:{y:17.8,inner:12,arch:3.8},m:"wide",cheek:1.2},{back:arm("M31 74Q10 72 2 56")+arm("M69 74Q90 72 98 56"),front:paw(1,54,-40)+paw(99,54,40)})
 +cloud(34,186,1.05)+cloud(166,186,1.05)+cloud(100,196,1.1)+[[26,66,1],[172,62,1.1],[48,96,.6],[186,110,.6]].map(a=>star(...a)).join(""));
return scenes;
}
