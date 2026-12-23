/* Panda scenes for the middle and the end of a lesson, a drill or a test (owner-approved
 * mock-up A, 2026-12-22). The body, face, colours and sizes are the canonical
 * Panda's (hsk-character-pack.js); only joints, faces and props move. A scene is
 * a pure function of time: hsk-panda-scenes.js plays it on the web, and
 * scripts/build_panda_result_scenes.mjs samples the same functions for Android,
 * so a scene is changed here and nowhere else.
 *
 * Presentation only: a scene never grades, rewards, plays sound or holds up a
 * button.
 */
(function (global) {
"use strict";
function mix() {
    var out = arguments[0], i, k, from;
    for (i = 1; i < arguments.length; i++) { from = arguments[i]; for (k in from) if (Object.prototype.hasOwnProperty.call(from, k)) out[k] = from[k]; }
    return out;
}
var I = "#29241F", F = "#FFFDF7", D = "#D9BE94", C = "#FFF2D9", A = "#9A4036", RED = "#E04A40", RED2 = "#B23530", GOLD = "#E9A916", GOLD2 = "#B97F06", JADE = "#2FA06A", JADE2 = "#1F7A4E", BLUE = "#2E86C1";
var E = { io: function (u) { return u < .5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2; }, out: function (u) { return 1 - Math.pow(1 - u, 3); }, in: function (u) { return u * u * u; }, lin: function (u) { return u; }, back: function (u) { return 1 + 2.7 * Math.pow(u - 1, 3) + 1.7 * Math.pow(u - 1, 2); } };
/* K: keyframes [[time,value,ease]] */
var times = function (n, fn) { var out = []; for (var i = 0; i < n; i++)
out.push(fn(i)); return out; };
var K = function (t) { var k = [].slice.call(arguments, 1); if (t <= k[0][0])
return k[0][1]; for (var i = 1; i < k.length; i++)
if (t <= k[i][0]) {
    var a = k[i - 1], b = k[i];
    return a[1] + (b[1] - a[1]) * E[b[2] || 'io']((t - a[0]) / (b[0] - a[0]));
} return k[k.length - 1][1]; };
var W = function (t, hz, amp, ph) {
if (ph === void 0) { ph = 0; }
return Math.sin((t * hz + ph) * Math.PI * 2) * amp;
}, on = function (t, a, b) { return t >= a && t < b; }, clamp = function (v, a, b) { return Math.max(a, Math.min(b, v)); };
var tr = function (x, y, r, s, s2) {
if (r === void 0) { r = 0; }
if (s === void 0) { s = 1; }
return "translate(".concat(x, " ").concat(y, ") rotate(").concat(r, ") scale(").concat(s).concat(s2 === undefined ? '' : ' ' + s2, ")");
};
var star = function (x, y, s, f, r) {
if (f === void 0) { f = GOLD; }
if (r === void 0) { r = 0; }
return "<path transform=\"".concat(tr(x, y, r, s), "\" d=\"M0-5L1.3-1.3 5 0 1.3 1.3 0 5-1.3 1.3-5 0-1.3-1.3Z\" fill=\"").concat(f, "\"/>");
};
var star5 = function (x, y, s, f, r) {
if (f === void 0) { f = GOLD; }
if (r === void 0) { r = 0; }
return "<path transform=\"".concat(tr(x, y, r, s), "\" d=\"M0-5 1.5-1.7 5-1.5 2.3.9 3.1 4.4 0 2.5-3.1 4.4-2.3.9-5-1.5-1.5-1.7Z\" fill=\"").concat(f, "\" stroke=\"").concat(f, "\" stroke-width=\"1\" stroke-linejoin=\"round\"/>");
};
function limb(x0, y0, h, w, paw) {
if (w === void 0) { w = 11; }
if (paw === void 0) { paw = 7.6; }
var x1 = h[0], y1 = h[1], _a = h[2], b = _a === void 0 ? 0 : _a, dx = x1 - x0, dy = y1 - y0, l = Math.hypot(dx, dy) || 1;
return "<path d=\"M".concat(x0, " ").concat(y0, "Q").concat((x0 + x1) / 2 - dy / l * b, " ").concat((y0 + y1) / 2 + dx / l * b, " ").concat(x1, " ").concat(y1, "\" fill=\"none\" stroke=\"").concat(I, "\" stroke-width=\"").concat(w, "\" stroke-linecap=\"round\"/><circle cx=\"").concat(x1, "\" cy=\"").concat(y1, "\" r=\"").concat(paw, "\" fill=\"").concat(I, "\"/>");
}
function face(p) {
var y = 39, out = [];
[38, 62].forEach(function (x, i) {
    var k = p.eyes || 'open';
    if (k === 'wink')
        k = i ? 'open' : 'smile';
    if (k === 'smile')
        out.push("<path d=\"M".concat(x - 5, " ").concat(y, "q5-6 10 0\" fill=\"none\" stroke=\"#fff\" stroke-width=\"2.7\" stroke-linecap=\"round\"/>"));
    else if (k === 'calm')
        out.push("<path d=\"M".concat(x - 5, " ").concat(y - 1, "q5 4.6 10 0\" fill=\"none\" stroke=\"#fff\" stroke-width=\"2.6\" stroke-linecap=\"round\"/>"));
    else if (k === 'squint')
        out.push("<path d=\"".concat(i ? "M".concat(x + 4, " ").concat(y - 4, "L").concat(x - 4, " ").concat(y, "L").concat(x + 4, " ").concat(y + 4) : "M".concat(x - 4, " ").concat(y - 4, "L").concat(x + 4, " ").concat(y, "L").concat(x - 4, " ").concat(y + 4), "\" fill=\"none\" stroke=\"#fff\" stroke-width=\"2.6\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/>"));
    else if (k === 'star')
        out.push(star5(x, y, 1.45 + (p.tw || 0) * .18, '#FFC93C', (p.tw || 0) * 8));
    else {
        var s = 1 - (p.blink || 0) * .92, b = k === 'wide' ? 1.18 : 1, br = p.brow || 0;
        out.push("<path d=\"M".concat(x - 4, " ").concat(30 - (p.lift || 0) - (i ? -br : br) * -.5, "q4-2 8 0\" fill=\"none\" stroke=\"").concat(F, "\" stroke-width=\"1.7\" stroke-linecap=\"round\" transform=\"rotate(").concat((i ? 1 : -1) * br * 4, " ").concat(x, " 30)\"/><g transform=\"translate(").concat(x, " ").concat(y, ") scale(").concat(b, " ").concat(b * s, ")\"><ellipse rx=\"5.2\" ry=\"6\" fill=\"#fff\"/><g transform=\"translate(").concat(p.px || 0, " ").concat(p.py || 0, ")\"><ellipse rx=\"3.3\" ry=\"4.25\" fill=\"").concat(I, "\"/><circle cx=\"-1\" cy=\"-1.4\" r=\"1.15\" fill=\"#fff\"/></g></g>"));
    }
});
if (p.shades !== undefined)
    out.push("<g transform=\"translate(0 ".concat(p.shades, ")\"><path d=\"M24 35H76\" stroke=\"#17130F\" stroke-width=\"3\" stroke-linecap=\"round\"/><path d=\"M26 34H47Q47 47 37 47 27 47 26 34ZM53 34H74Q73 47 63 47 53 47 53 34Z\" fill=\"#17130F\" stroke=\"#4A423A\" stroke-width=\"1\"/><path d=\"M31 37l6 0-5 6ZM58 37l6 0-5 6Z\" fill=\"#fff\" opacity=\".5\"/></g>"));
return out.join('');
}
function mouth(p) {
var j = p.jaw === undefined ? 1 : p.jaw;
switch (p.mouth || 'smile') {
    case 'open': return "<g transform=\"translate(50 55) scale(1 ".concat(j, ") translate(-50 -55)\"><path d=\"M42 55Q50 57 58 55Q57 64 50 64Q43 64 42 55\" fill=\"").concat(A, "\"/><path d=\"M45.5 62Q50 57.5 54.5 62Q50 65 45.5 62\" fill=\"#F99A8D\"/></g>");
    case 'o': return "<ellipse cx=\"50\" cy=\"59\" rx=\"2.9\" ry=\"".concat(3.3 * j, "\" fill=\"").concat(A, "\"/>");
    case 'grit': return "<rect x=\"43.5\" y=\"55.5\" width=\"13\" height=\"5.6\" rx=\"2.4\" fill=\"#fff\" stroke=\"".concat(I, "\" stroke-width=\"1.7\"/><path d=\"M47 56v5M50 56v5M53 56v5\" stroke=\"").concat(I, "\" stroke-width=\".9\"/>");
    case 'chew': return "<ellipse cx=\"".concat(50 + (p.cx || 0), "\" cy=\"58.5\" rx=\"4.2\" ry=\"").concat(1.4 + j, "\" fill=\"").concat(A, "\"/>");
    case 'small': return "<path d=\"M46 57.5q4 3 8 0\" fill=\"none\" stroke=\"".concat(I, "\" stroke-width=\"2.2\" stroke-linecap=\"round\"/>");
    case 'plead': return "<path d=\"M46.5 59q3.5-2.6 7 0\" fill=\"none\" stroke=\"".concat(I, "\" stroke-width=\"2.2\" stroke-linecap=\"round\"/>");
    default: return "<path d=\"M44 57q6 5 12 0\" fill=\"none\" stroke=\"".concat(I, "\" stroke-width=\"2.3\" stroke-linecap=\"round\"/>");
}
}
function draw(p) {
var h = p.head || {}, cx = 50 + (p.x || 0), fl = p.fl || [0, 0, 0], fr = p.fr || [0, 0, 0], L = p.L || [17, 86, -3], R = p.R || [83, 86, 3], sh = p.sh === undefined ? clamp(1 + (p.y || 0) / 70, .35, 1.15) : p.sh;
var foot = function (x, f) { return "<ellipse rx=\"9\" ry=\"6\" fill=\"".concat(I, "\" transform=\"translate(").concat(x + f[0], " ").concat(98 + f[1], ") rotate(").concat(f[2] || 0, ")\"/>"); };
var aL = limb(35, 68, L), aR = limb(65, 68, R), ch = p.cheek || 1;
return "".concat(p.world || '').concat(p.noshadow ? '' : "<ellipse cx=\"".concat(cx + (p.shx || 0), "\" cy=\"104\" rx=\"").concat(27 * sh, "\" ry=\"").concat(5 * sh, "\" fill=\"#211D17\" opacity=\".2\"/>"), "\n  <g transform=\"translate(").concat(p.x || 0, " ").concat(p.y || 0, ") rotate(").concat(p.rot || 0, " ").concat(p.piv ? p.piv.join(' ') : '50 100', ") translate(50 104) scale(").concat(p.sx || 1, " ").concat(p.sy || 1, ") translate(-50 -104)\">\n  ").concat(p.back || '').concat(p.Lf ? '' : aL).concat(p.Rf ? '' : aR).concat(p.legL ? limb(42, 90, p.legL, 11, 0) + "<ellipse rx=\"6.5\" ry=\"9.5\" fill=\"".concat(I, "\" transform=\"translate(").concat(p.legL[0], " ").concat(p.legL[1], ") rotate(").concat(p.legL[3] || 0, ")\"/>") : foot(38, fl)).concat(p.legR ? limb(58, 90, p.legR, 11, 0) + "<ellipse rx=\"6.5\" ry=\"9.5\" fill=\"".concat(I, "\" transform=\"translate(").concat(p.legR[0], " ").concat(p.legR[1], ") rotate(").concat(p.legR[3] || 0, ")\"/>") : foot(62, fr), "\n  <path d=\"M31 96q-6-28 9-39h22q16 10 9 39-20 9-40 0z\" fill=\"").concat(D, "\" opacity=\".26\"/><path d=\"M28 94q-4-26 9-35h26q13 9 9 35-22 8-44 0z\" fill=\"").concat(F, "\" stroke=\"").concat(I, "\" stroke-width=\"3\"/><ellipse cx=\"50\" cy=\"80\" rx=\"14\" ry=\"10\" fill=\"").concat(C, "\"/><ellipse cx=\"43\" cy=\"71\" rx=\"9\" ry=\"4\" fill=\"#fff\" opacity=\".72\"/>\n  ").concat(p.mid || '', "<g transform=\"translate(").concat(h.x || 0, " ").concat(h.y || 0, ") rotate(").concat(h.r || 0, " 50 62)\">").concat(p.hback || '', "<g transform=\"translate(0 ").concat(p.ear || 0, ")\"><circle cx=\"28\" cy=\"18\" r=\"12\" fill=\"").concat(I, "\"/><circle cx=\"72\" cy=\"18\" r=\"12\" fill=\"").concat(I, "\"/></g>\n  <circle cx=\"50\" cy=\"40\" r=\"29\" fill=\"").concat(F, "\" stroke=\"").concat(I, "\" stroke-width=\"3\"/><path d=\"M62 14q17 13 16 28-2 18-19 25 12-18 3-53z\" fill=\"").concat(D, "\" opacity=\".26\"/>\n  <ellipse cx=\"38\" cy=\"38\" rx=\"9\" ry=\"12\" fill=\"").concat(I, "\" transform=\"rotate(-12 38 38)\"/><ellipse cx=\"62\" cy=\"38\" rx=\"9\" ry=\"12\" fill=\"").concat(I, "\" transform=\"rotate(12 62 38)\"/>").concat(face(p), "\n  <ellipse cx=\"50\" cy=\"53\" rx=\"11\" ry=\"8\" fill=\"").concat(C, "\"/><path d=\"M46 49q4-3 8 0-2 4-4 4-2 0-4-4z\" fill=\"").concat(I, "\"/>").concat(mouth(p), "\n  <ellipse cx=\"30\" cy=\"50\" rx=\"").concat(4.5 * ch, "\" ry=\"").concat(3 * ch, "\" fill=\"#F2B4BC\"/><ellipse cx=\"70\" cy=\"50\" rx=\"").concat(4.5 * ch, "\" ry=\"").concat(3 * ch, "\" fill=\"#F2B4BC\"/>").concat(p.hat || '', "</g>\n  ").concat(p.front || '').concat(p.Lf ? aL : '').concat(p.Rf ? aR : '').concat(p.top || '', "</g>").concat(p.over || '');
}
/* shared entrances: a drop with a squash; returns y, sx, sy */
var drop = function (t, d) {
if (d === void 0) { d = .46; }
return ({ y: K(t, [0, -150], [d, 0, 'in']), sx: K(t, [d, 1], [d + .09, 1.16, 'out'], [d + .28, .96], [d + .44, 1]), sy: K(t, [d, 1], [d + .09, .8, 'out'], [d + .28, 1.06], [d + .44, 1]) });
};
var blink = function (t) {
var at = [];
for (var _i = 1; _i < arguments.length; _i++) {
    at[_i - 1] = arguments[_i];
}
var b = 0;
at.forEach(function (a) { b = Math.max(b, 1 - Math.abs(t - a) / .075); });
return clamp(b, 0, 1);
};
var confetti = function (t, t0) {
if (t0 === void 0) { t0 = .6; }
if (t < t0)
    return '';
var s = '';
var c = [GOLD, RED, '#fff', BLUE, '#F2A9B5', '#FFE28F'];
for (var i = 0; i < 34; i++) {
    var a = (i * 137.5) % 360 * Math.PI / 180, u = t - t0, v = 70 + (i * 37) % 60, x = 50 + Math.cos(a) * v * Math.min(1, u * 1.6) + W(t, .7, 4, i / 7), y = 30 + Math.sin(a) * v * .55 * Math.min(1, u * 1.6) + u * u * 17 * (1 + (i % 5) * .12) - 14 * Math.min(1, u * 2);
    if (y > 112)
        continue;
    s += "<rect x=\"-2.4\" y=\"-1.6\" width=\"4.8\" height=\"3.2\" rx=\".8\" fill=\"".concat(c[i % 6], "\" transform=\"").concat(tr(x.toFixed(1), y.toFixed(1), i * 40 + t * 260, 1, Math.cos(t * 7 + i).toFixed(2)), "\"/>");
}
return s;
};
var trophy = function (x, y, r, s) {
if (s === void 0) { s = 1; }
return "<g transform=\"".concat(tr(x, y, r, s), "\"><path d=\"M-10-17H-17Q-17-5-6-4M10-17H17Q17-5 6-4\" fill=\"none\" stroke=\"#D18C15\" stroke-width=\"3.4\" stroke-linecap=\"round\"/><path d=\"M-11-21H11Q11-2 0-2-11-2-11-21\" fill=\"#F6BA34\" stroke=\"#D18C15\" stroke-width=\"1.6\"/><path d=\"M-7-17Q-7-9-3-6\" fill=\"none\" stroke=\"#FFF2D9\" stroke-width=\"2.6\" stroke-linecap=\"round\"/>").concat(star5(1, -13, .85, '#fff'), "<path d=\"M0-2V4\" stroke=\"#D18C15\" stroke-width=\"4\"/><rect x=\"-7.5\" y=\"3\" width=\"15\" height=\"5\" rx=\"1.6\" fill=\"#B97F06\"/></g>");
};
var note = function (x, y, r, s, f) { return "<g transform=\"".concat(tr(x, y, r, s), "\"><path d=\"M-3 5V-8L7-10V3\" fill=\"none\" stroke=\"").concat(f, "\" stroke-width=\"2.4\" stroke-linejoin=\"round\"/><ellipse cx=\"-5.4\" cy=\"5.4\" rx=\"3.4\" ry=\"2.6\" fill=\"").concat(f, "\"/><ellipse cx=\"4.6\" cy=\"3.4\" rx=\"3.4\" ry=\"2.6\" fill=\"").concat(f, "\"/></g>"); };
var scarf = function (t, fl) {
if (fl === void 0) { fl = 0; }
return "<path d=\"M35 65q15 5 30 0l-2 7q-13 4-26 0Z\" fill=\"".concat(RED, "\"/><path d=\"M39 69q").concat(-8 - fl * 8, " ").concat(8 - fl * 7 + W(t, 3, 2), " ").concat(-9 - fl * 22, " ").concat(16 - fl * 18 + W(t, 3, 3, .2), "l").concat(6 + fl * 2, " ").concat(2 + fl * 3, "q").concat(4 + fl * 8, " ").concat(-7 + fl * 3, " ").concat(11 + fl * 14, " ").concat(-12 + fl * 9, "Z\" fill=\"").concat(RED2, "\"/>");
};
var HEADPHONES = "<path d=\"M19 37Q20 6 50 6T81 37\" fill=\"none\" stroke=\"#3A332C\" stroke-width=\"5\"/><path d=\"M23 30Q27 10 50 9.5\" fill=\"none\" stroke=\"#8D8172\" stroke-width=\"1.6\" stroke-linecap=\"round\"/><rect x=\"13\" y=\"31\" width=\"11\" height=\"19\" rx=\"5.5\" fill=\"".concat(RED, "\" stroke=\"").concat(RED2, "\" stroke-width=\"1.5\"/><rect x=\"76\" y=\"31\" width=\"11\" height=\"19\" rx=\"5.5\" fill=\"").concat(RED, "\" stroke=\"").concat(RED2, "\" stroke-width=\"1.5\"/>");
var S = {
/* ---- perfect ---- */
trophy: function (t) {
    var d = drop(t), up = K(t, [.55, 0], [.95, 1, 'back']), pump = t > 1.1 ? Math.abs(Math.sin((t - 1.1) * Math.PI * 1.35)) * clamp((2.9 - t) * 2, 0, 1) : 0;
    var hx = K(t, [.55, 78], [.95, 92, 'back']), hy = 66 - 26 * up - pump * 7;
    return draw(mix(mix({}, d), { y: d.y - pump * 7, rot: up * -3, head: { r: up * 7 + pump * 3, x: up * -2 }, ear: -pump * 2, eyes: t > .85 ? 'star' : 'open', tw: W(t, 1.6, 1), mouth: t > .6 ? 'open' : 'smile', jaw: .8 + pump * .4, L: [K(t, [.55, 17], [.95, 20]), K(t, [.55, 86], [.95, 82]), -13], R: [hx, hy, 5], back: up > .02 ? '' : '', world: confetti(t, .9), top: t > .5 ? trophy(hx, hy - 9, 8 + W(t, 1.35, 4), 1 + up * .12) : '', over: t > 1 ? star(118, -6 + W(t, 1, 2), .9 + W(t, 1.9, .6), '#fff') + star(78, -14, .7 + W(t, 1.7, .6, .4), '#fff') + star(122, 24, .6 + W(t, 2.1, .5, .7), '#fff') : '' }));
},
kick: function (t) {
    var d = drop(t, .4), w = K(t, [.62, 0], [.92, 1], [1.02, 0, 'in']), k = K(t, [.92, 0], [1.03, 1, 'out'], [1.55, 1], [1.85, 0]), br = t > 1.02 ? t - 1.02 : 0, sal = K(t, [1.9, 0], [2.15, 1, 'back']);
    var board = function (s) { return "<rect x=\"-4\" y=\"".concat(s < 0 ? -23 : 0, "\" width=\"8\" height=\"23\" rx=\"1.5\" fill=\"#D9A25C\" stroke=\"#8A5A2B\" stroke-width=\"1.6\"/><path d=\"M-1 ").concat(s < 0 ? -19 : 4, "v14M2 ").concat(s < 0 ? -17 : 6, "v10\" stroke=\"#B87F3C\" stroke-width=\"1\"/>"); };
    var boards = br ? "<g transform=\"".concat(tr(116 + br * 46, 62 - br * 62 + br * br * 150, br * 330), "\" opacity=\"").concat(clamp(1.7 - br, 0, 1), "\">").concat(board(-1), "</g><g transform=\"").concat(tr(117 + br * 30, 66 - br * 14 + br * br * 130, -br * 260), "\" opacity=\"").concat(clamp(1.7 - br, 0, 1), "\">").concat(board(1), "</g>") : "<g transform=\"translate(114 64) scale(".concat(K(t, [.3, 0], [.55, 1, 'back']), ")\">").concat(board(-1)).concat(board(1), "</g>");
    var pow = br && br < .32 ? "<g transform=\"".concat(tr(108, 62, br * 60, .5 + br * 4.4), "\" opacity=\"").concat(1 - br * 2.6, "\"><path d=\"M0-13 3.4-5 11-9 7-1.5 15 1 6.6 4 10 11.5 2.6 7.4 0 15-3 7.4-10.5 11 -6.6 4-15 1-7-1.6-11-9-3.4-5Z\" fill=\"#fff\"/></g>") : '';
    return draw(mix(mix({}, d), { x: w * -6 - k * 4, rot: w * -6 - k * 19, piv: [44, 100], head: { r: w * 5 + k * 15 }, eyes: k > .4 ? 'squint' : sal > .5 ? 'smile' : 'open', brow: -1.6 * (1 - sal), mouth: k > .3 ? 'open' : 'smile', L: sal > .02 ? [17 + sal * 28, 86 - sal * 10, -3 - sal * 8] : [17 + w * 12 - k * 13, 86 - w * 24 - k * 26, -8], R: sal > .02 ? [83 - sal * 28, 86 - sal * 10, 3 + sal * 8] : [83 - w * 16 - k * 2, 86 - w * 22 - k * 26, 8], Lf: sal > .3 || w > .3, Rf: sal > .3 || w > .3, legR: k > .03 ? [62 + k * 37, 96 - k * 26, -3 * k, -90 * k + 0 + k * 8] : undefined, hat: "<path d=\"M22.5 29Q50 17 77.5 29L78.6 35Q50 23 21.4 35Z\" fill=\"".concat(RED, "\"/><path d=\"M23 31q-10 ").concat(2 + W(t, 2.4, 2), "-15 ").concat(10 + W(t, 2.4, 3, .2), "l5 2q4-6 11-7M22 33q-7 7-7 ").concat(15 + W(t, 2.2, 2, .4), "l5-1q0-7 5-11\" fill=\"").concat(RED2, "\"/>"), world: boards, over: pow + (sal > .6 ? star(8, 20, .9 + W(t, 1.8, .5), '#fff') + star(95, 14, .8 + W(t, 1.5, .5, .5), '#fff') : '') }));
},
/* ---- good ---- */
dance: function (t) {
    var d = drop(t, .4), g = clamp((t - .5) * 3, 0, 1), b = t * 2.2, s = Math.sin(b * Math.PI), bo = Math.abs(Math.cos(b * Math.PI));
    var up = function (v) { return clamp(v, 0, 1); };
    var n = '';
    for (var i = 0; i < 6; i++) {
        var u = ((t - .6) * .55 + i / 6) % 1;
        if (t < .6 + i * .12)
            continue;
        n += "<g opacity=\"".concat(Math.sin(u * Math.PI), "\">").concat(note((i % 2 ? 116 : -14) + W(u, 1.5, 6, i / 5), 66 - u * 88, W(u, 1, 14, i / 4), .85 + (i % 3) * .14, i % 2 ? '#fff' : JADE2), "</g>");
    }
    return draw(mix(mix({}, d), { x: s * 5 * g, y: d.y - bo * 4 * g, rot: s * 7 * g, sx: d.sx * (1 + (1 - bo) * .035 * g), sy: d.sy * (1 - (1 - bo) * .05 * g), head: { r: -s * 9 * g, y: (1 - bo) * 2 * g }, eyes: 'smile', mouth: 'open', jaw: .75 + bo * .35, cheek: 1.1, L: [17 - 6 * up(s) * g, 86 - 46 * up(s) * g, -3 + 9 * up(s)], R: [83 + 6 * up(-s) * g, 86 - 46 * up(-s) * g, 3 - 9 * up(-s)], fl: [0, -6 * up(s) * g, -12 * up(s) * g], fr: [0, -6 * up(-s) * g, 12 * up(-s) * g], hat: HEADPHONES, world: n }));
},
drum: function (t) {
    var d = drop(t, .4), h = t > .65 ? (t - .65) * 3.1 : 0, fin = on(t, 2.35, 3.05), q = h % 1, l = Math.floor(h) % 2, hit = function (side) { return h && !fin && t < 2.35 ? (l === side ? Math.sin(clamp(q * 1.25, 0, 1) * Math.PI) : .12) : 0; };
    var big = K(t, [2.35, 0], [2.6, 1, 'back'], [2.78, 1], [2.86, 0, 'in']), a = [Math.max(hit(0), big), Math.max(hit(1), big)], bang = t > 2.86 ? t - 2.86 : 0, vib = (h && t < 2.35 ? (1 - q) * 1.4 : 0) + (bang && bang < .4 ? (.4 - bang) * 7 : 0);
    var st = function (s, k) { var x = 50 + s * (23 + k * 16), y = 68 - k * 26; return { h: [x, y, s * (k > .4 ? -5 : 7)], e: "<path d=\"M".concat(x, " ").concat(y, "L").concat(50 + s * (9 + k * 27), " ").concat(76 - k * 46, "\" stroke=\"#D9A25C\" stroke-width=\"3.6\" stroke-linecap=\"round\"/><circle cx=\"").concat(50 + s * (9 + k * 27), "\" cy=\"").concat(76 - k * 46, "\" r=\"3.4\" fill=\"#fff\" stroke=\"#D9BE94\"/>") }; };
    var L = st(-1, a[0]), R = st(1, a[1]);
    var ring = function (u, s) {
        if (s === void 0) { s = 1; }
        return u >= 0 && u < 1 ? "<ellipse cx=\"50\" cy=\"78\" rx=\"".concat(28 + u * 36 * s, "\" ry=\"").concat(7 + u * 12 * s, "\" fill=\"none\" stroke=\"#fff\" stroke-width=\"").concat(3 * (1 - u), "\" opacity=\"").concat(1 - u, "\"/>") : '';
    };
    var drum = "<g transform=\"translate(50 104) scale(".concat(1 + vib * .02, " ").concat(1 - vib * .022, ") translate(-50 -104)\"><path d=\"M25 79Q20 92 27 104 50 112 73 104 80 92 75 79Z\" fill=\"").concat(RED, "\" stroke=\"").concat(RED2, "\" stroke-width=\"2\"/>").concat([31, 41, 50, 59, 69].map(function (x) { return "<circle cx=\"".concat(x, "\" cy=\"").concat(85 + (1 - Math.abs(x - 50) / 22) * 3, "\" r=\"1.6\" fill=\"#F6BA34\"/><circle cx=\"").concat(x, "\" cy=\"").concat(100 + (1 - Math.abs(x - 50) / 22) * 3.4, "\" r=\"1.6\" fill=\"#F6BA34\"/>"); }).join(''), "<ellipse cx=\"50\" cy=\"79\" rx=\"25.5\" ry=\"7\" fill=\"#FFF6E2\" stroke=\"#D18C15\" stroke-width=\"2.4\"/></g>");
    return draw(mix(mix({}, d), { y: d.y - big * 7, head: { r: (l ? 1 : -1) * (h && t < 2.35 ? 4 : 0), y: vib * .6 }, ear: -vib, eyes: big > .4 ? 'wide' : 'smile', mouth: 'open', jaw: .8 + big * .35, L: L.h, R: R.h, Lf: 1, Rf: 1, front: drum + L.e + R.e, world: ring(h && t < 2.35 ? q : -1) + ring(bang * 1.7, 1.7) + ring(bang * 1.7 - .22, 1.5), over: bang ? times(9, function (i) { return star(50 + Math.cos(i * .7 + .4) * (30 + bang * 70) * (i % 2 ? 1 : -1), 70 - Math.abs(Math.sin(i * 1.3 + .6)) * (20 + bang * 74), clamp(1.5 - bang * 1.5, 0, 1.4), i % 3 ? '#fff' : '#FFC93C'); }).join('') : '' }));
},
bamboo: function (t) {
    var d = drop(t, .42), e = clamp((t - .75) * 4, 0, 1), c = t > .75 ? (t - .75) * 3.4 : 0, bite = Math.floor(c), q = c % 1, eat = Math.min(24, bite * 3 + Math.min(1, q * 3) * 3) * (t > .75 ? 1 : 0), done = t > 3.0, ch = Math.abs(Math.sin(c * Math.PI));
    var x0 = 57, y0 = 60, ux = .5, uy = .866, len = 64 - eat;
    var at = function (k) { return [x0 + ux * k, y0 + uy * k]; };
    var seg = [];
    for (var k = 0; k < len; k += 15)
        seg.push(at(k + ((60 - eat) % 15 + 15) % 15));
    var stalk = "<g><path d=\"M".concat(x0, " ").concat(y0, "L").concat(at(len * .72).join(' '), "\" stroke=\"").concat(JADE2, "\" stroke-width=\"9.4\" stroke-linecap=\"round\"/><path d=\"M").concat(x0, " ").concat(y0, "L").concat(at(len * .72).join(' '), "\" stroke=\"#63BE6E\" stroke-width=\"6.4\" stroke-linecap=\"round\"/><path d=\"M").concat(x0 - 1.4, " ").concat(y0 + 2, "L").concat(at(len * .68).map(function (v, i) { return v - (i ? -.4 : 1.6); }).join(' '), "\" stroke=\"#A8E3A4\" stroke-width=\"1.7\" stroke-linecap=\"round\"/>").concat(seg.filter(function (s) { return s[1] < at(len * .7)[1]; }).map(function (s) { return "<path d=\"M".concat(s[0] - 4, " ").concat(s[1] + 2.3, "L").concat(s[0] + 4, " ").concat(s[1] - 2.3, "\" stroke=\"").concat(JADE2, "\" stroke-width=\"1.8\"/>"); }).join(''), "<g transform=\"").concat(tr(at(len * .6)[0], at(len * .6)[1], W(t, 1.2, 5)), "\"><path d=\"M0 0Q12-10 25-7 15 4 0 0ZM0 0Q14 1 22 11 8 12 0 0Z\" fill=\"").concat(JADE, "\" stroke=\"").concat(JADE2, "\" stroke-width=\"1\"/></g></g>");
    var cr = '';
    if (t > .8 && !done)
        for (var i = 0; i < 5; i++) {
            var u = (q + i * .2) % 1;
            cr += "<rect x=\"".concat(52 + (i - 2) * 4 * u * 2.4, "\" y=\"").concat(62 + u * u * 36, "\" width=\"2.6\" height=\"1.8\" rx=\".7\" fill=\"#7CCB82\" opacity=\"").concat(1 - u, "\"/>");
        }
    var lf = '';
    for (var i = 0; i < 5; i++) {
        var u = ((t * .34) + i / 5) % 1;
        lf += "<path d=\"M0 0Q6-5 13-3 7 3 0 0Z\" fill=\"".concat(i % 2 ? '#fff' : JADE2, "\" opacity=\"").concat(Math.sin(u * Math.PI) * .85, "\" transform=\"").concat(tr(-34 + i * 42 + W(u, 1.4, 8, i), -46 + u * 140, u * 220 + i * 50), "\"/>");
    }
    return draw(mix(mix({}, d), { rot: W(t, .55, 1.6), head: { r: 4 + ch * 2 * e, y: ch * 1.4 * e }, eyes: done ? 'wink' : 'calm', mouth: done ? 'open' : 'chew', jaw: done ? 1 : ch * 2.2, cx: W(c, .5, 1.6), cheek: 1 + ch * .34 * e, L: [63, 72, -12], R: [79, 86, 10], Lf: 1, Rf: 1, front: stalk, fl: [-7, 2, -24 + W(t, 1.1, 8)], fr: [7, 2, 24 - W(t, 1.1, 8)], world: lf, over: cr }));
},
/* ---- fast ---- */
flight: function (t) {
    var x = K(t, [0, -190], [.7, 8, 'out'], [1, 0]), y = K(t, [0, 64], [.7, -14, 'out'], [1, -8]) + W(t, .75, 4), r = K(t, [0, -32], [.75, -8], [1.1, -13]) + W(t, .75, 2, .2), f = 1 + W(t, 9, .16) + W(t, 13, .1, .3);
    var w = '';
    for (var i = 0; i < 11; i++) {
        var u = ((t * 1.9) + i * .137) % 1, L = 14 + (i * 13) % 22;
        w += "<path d=\"M".concat(150 - u * 250, " ").concat(-38 + (i * 29) % 132, "h").concat(-L, "\" stroke=\"#fff\" stroke-width=\"").concat(2 + (i % 3), "\" stroke-linecap=\"round\" opacity=\"").concat(.35 + .4 * Math.sin(u * Math.PI), "\"/>");
    }
    var cloud = function (u, yy, s) { return "<g transform=\"".concat(tr(165 - u * 260, yy, 0, s), "\" fill=\"#fff\" opacity=\".85\"><ellipse rx=\"16\" ry=\"7\"/><circle cx=\"-6\" cy=\"-5\" r=\"7\"/><circle cx=\"5\" cy=\"-7\" r=\"9\"/></g>"); };
    w += cloud((t * .62) % 1, 96, .9) + cloud((t * .62 + .5) % 1, -22, .65);
    var flight = "<g transform=\"translate(0 2)\"><g transform=\"translate(-6 98) scale(".concat(f, " 1)\"><path d=\"M0-9Q-26-10-40 0-26 10 0 9Z\" fill=\"#FF7A1A\"/><path d=\"M0-6Q-16-6-25 0-16 6 0 6Z\" fill=\"#FFC93C\"/><path d=\"M0-3Q-8-3-12 0-8 3 0 3Z\" fill=\"#fff\"/></g><path d=\"M6 88-8 76 2 100-8 120 8 108Z\" fill=\"").concat(RED2, "\"/><path d=\"M-6 86H74Q104 88 116 98 104 108 74 110H-6Q-10 98-6 86Z\" fill=\"#fff\" stroke=\"").concat(I, "\" stroke-width=\"3\" stroke-linejoin=\"round\"/><path d=\"M86 88.6Q106 91 116 98 106 105 86 107.6 92 98 86 88.6Z\" fill=\"").concat(RED, "\"/><circle cx=\"70\" cy=\"98\" r=\"6\" fill=\"#BCDCF1\" stroke=\"").concat(I, "\" stroke-width=\"2.2\"/><path d=\"M4 86V110\" stroke=\"").concat(RED, "\" stroke-width=\"5\"/></g>");
    return draw({ x: x, y: y, rot: r, piv: [50, 90], noshadow: 1, head: { r: 4 + W(t, .75, 3, .4), x: 1 }, eyes: t < .8 ? 'squint' : 'open', px: 1.4, blink: blink(t, 1.7, 2.9), mouth: 'open', jaw: .95 + W(t, 2, .12), ear: W(t, 5, .7), L: [28, 86, -6], R: [94, 52 + W(t, .75, 3), -5], Lf: 1, Rf: 1, mid: scarf(t, 1), fl: [-14, -3, 20], fr: [-2, -3, -14], front: flight, world: w, back: '' });
},
skate: function (t) {
    var x = K(t, [0, -170], [.62, 4, 'out'], [.95, 0]), cr = K(t, [.85, 0], [1.02, 1], [1.12, 0, 'out']), air = on(t, 1.1, 1.78) ? (t - 1.1) / .68 : 0, j = air ? Math.sin(air * Math.PI) : 0, ld = K(t, [1.78, 0], [1.86, 1, 'out'], [2.1, 0]), cool = K(t, [2.1, -58], [2.42, 0, 'in']), big = clamp((t - 2.45) * 5, 0, 1);
    var board = "<g transform=\"".concat(tr(50 + x, 103 - j * 30, air * 360 + K(t, [0, -10], [.6, 0])), "\"><path d=\"M-34-3Q-30 2-24 2H24Q30 2 34-3\" fill=\"none\" stroke=\"").concat(I, "\" stroke-width=\"7.4\" stroke-linecap=\"round\"/><path d=\"M-34-3Q-30 2-24 2H24Q30 2 34-3\" fill=\"none\" stroke=\"#FFC93C\" stroke-width=\"4\" stroke-linecap=\"round\"/><circle cx=\"-19\" cy=\"9\" r=\"4.6\" fill=\"#fff\" stroke=\"").concat(I, "\" stroke-width=\"2.4\"/><circle cx=\"19\" cy=\"9\" r=\"4.6\" fill=\"#fff\" stroke=\"").concat(I, "\" stroke-width=\"2.4\"/></g>");
    var w = '';
    if (t < 1)
        for (var i = 0; i < 6; i++)
            w += "<path d=\"M".concat(x - 14 - i * 7, " ").concat(40 + i * 11, "h").concat(-(30 + i * 6) * (1 - t), "\" stroke=\"#fff\" stroke-width=\"3.4\" stroke-linecap=\"round\" opacity=\"").concat(1 - t, "\"/>");
    if (ld > 0)
        w += [-1, 1].map(function (s) { return "<circle cx=\"".concat(50 + s * (40 + ld * 14), "\" cy=\"104\" r=\"").concat(5 * ld, "\" fill=\"#fff\" opacity=\"").concat(.9 - ld * .3, "\"/><circle cx=\"").concat(50 + s * (52 + ld * 18), "\" cy=\"100\" r=\"").concat(3.4 * ld, "\" fill=\"#fff\" opacity=\"").concat(.8 - ld * .3, "\"/>"); }).join('');
    return draw({ x: x, y: -9 - j * 46 + ld * 3, sx: 1 + cr * .1 + ld * .12, sy: 1 - cr * .16 - ld * .18, rot: K(t, [0, 12], [.7, -4], [1, 0]) + j * -7, sh: 1 - j * .45, shx: 0, head: { r: j * 8 + big * W(t, .8, 3) }, eyes: j > .1 ? 'wide' : 'open', shades: t > 2.08 ? cool : undefined, mouth: t > 1.1 && t < 2.1 ? 'open' : 'smile',
        L: [17 - j * 8, 86 - 28 * Math.max(j, .55 * (1 - clamp(t - 2, 0, 1) * 0)), -7], R: big > .02 ? [83 + big * 7, 86 - big * 44, 3 - big * 8] : [83 + j * 8, 86 - 28 * Math.max(j, .55), 7], fl: [-4, j * -6, 0], fr: [4, j * -6, 0], world: w + board, over: big > .8 ? star(88, 10, 1 + W(t, 1.6, .5), '#fff') + star(8, 16, .7 + W(t, 1.9, .5, .4), '#fff') : '' });
},
/* ---- hard lesson, finished anyway ---- */
weights: function (t) {
    var d = drop(t, .36), g = K(t, [.45, 0], [.68, 1]), l1 = K(t, [.85, 0], [1.35, 1, 'out']), l2 = K(t, [1.72, 0], [2.0, 1, 'back']), sh = on(t, .8, 1.8) ? W(t, 14, 1.1) : l2 > .9 && t < 2.6 ? W(t, 11, .7) : 0, win = t > 2.15;
    var by = 95 - 30 * l1 - 43 * l2, hy = by, hx = 22 - 14 * l2;
    var bar = "<g transform=\"translate(".concat(sh, " ").concat(by + (l2 > .5 ? W(t, 1.2, 1) : 0), ") rotate(").concat(sh * .7, " 50 0)\"><path d=\"M-30 0H130\" stroke=\"#7C8790\" stroke-width=\"4.6\" stroke-linecap=\"round\"/><path d=\"M-30-1H130\" stroke=\"#C7D0D6\" stroke-width=\"1.4\" stroke-linecap=\"round\"/>").concat([[-20, 17, RED, RED2], [-28, 12, BLUE, '#1F6596'], [120, 17, RED, RED2], [128, 12, BLUE, '#1F6596']].map(function (q) { return "<rect x=\"".concat(q[0] - 4, "\" y=\"").concat(-q[1], "\" width=\"8\" height=\"").concat(q[1] * 2, "\" rx=\"3.4\" fill=\"").concat(q[2], "\" stroke=\"").concat(q[3], "\" stroke-width=\"1.8\"/>"); }).join(''), "</g>");
    var sweat = on(t, .95, 1.95) ? [0, 1, 2].map(function (i) { var u = ((t - .95) * 1.6 + i / 3) % 1; return "<path d=\"M0-4Q4 2 0 4-4 2 0-4Z\" fill=\"#fff\" stroke=\"#6CC2EC\" stroke-width=\"1\" opacity=\"".concat(1 - u, "\" transform=\"").concat(tr(i % 2 ? 84 + u * 16 : 16 - u * 16, 20 - u * 16 + u * u * 20, i % 2 ? -30 : 30, .9), "\"/>"); }).join('') : '';
    return draw(mix(mix({}, d), { sy: d.sy * (1 - g * .1 * (1 - l1) - (on(t, 1.5, 1.74) ? .09 : 0)), sx: d.sx * (1 + g * .06 * (1 - l1)), head: { x: sh * .6, y: g * (1 - l1) * 5, r: win ? W(t, .8, 3) : 0 }, eyes: win ? 'smile' : t > .8 ? 'squint' : 'open', py: g * 1.4, mouth: win ? 'open' : t > .8 ? 'grit' : 'smile', cheek: 1 + l1 * .25, L: [hx + sh, g > .02 ? 86 + (hy - 86) * g : 86, -5 - l2 * 2], R: [100 - hx + sh, g > .02 ? 86 + (hy - 86) * g : 86, 5 + l2 * 2], Lf: l2 < .4, Rf: l2 < .4, back: l2 >= .4 ? bar : '', front: l2 < .4 ? bar : '', fl: [-6 * g, 0, 0], fr: [6 * g, 0, 0], over: sweat + (win ? star(50, -24, 1.1 + W(t, 1.7, .4), '#fff') + star(18, -16, .7 + W(t, 1.4, .4, .3), '#fff') + star(84, -17, .8 + W(t, 1.9, .4, .6), '#fff') : '') }));
},
tea: function (t) {
    var d = drop(t, .42), s = K(t, [1.0, 0], [1.35, 1], [1.95, 1], [2.25, 0]), ah = K(t, [2.25, 0], [2.55, 1]), cy = 82 - s * 21;
    var st = '';
    for (var i = 0; i < 4; i++) {
        var u = ((t * .5) + i / 4) % 1;
        st += "<path d=\"M".concat(43 + i * 4.6 + W(u, 1, 2.6, i / 3), " ").concat(cy - 12 - u * 30, "q").concat(W(u, 1, 5, i / 4), "-6 0-11\" fill=\"none\" stroke=\"#fff\" stroke-width=\"3\" stroke-linecap=\"round\" opacity=\"").concat(Math.sin(u * Math.PI) * .9 * (1 - s * .6), "\"/>");
    }
    var cup = "<g transform=\"translate(50 ".concat(cy, ") rotate(").concat(-s * 5, ")\"><path d=\"M-12-9H12Q12 8 5 10H-5Q-12 8-12-9Z\" fill=\"#fff\" stroke=\"#2A5E8C\" stroke-width=\"2\"/><path d=\"M-10-2q5 5 10 0t10 0\" fill=\"none\" stroke=\"").concat(BLUE, "\" stroke-width=\"2\"/><ellipse cy=\"-9\" rx=\"12\" ry=\"3.2\" fill=\"#C98B3C\" stroke=\"#2A5E8C\" stroke-width=\"1.6\"/></g>");
    var cushion = "<g transform=\"scale(1 1)\"><path d=\"M12 101Q50 90 88 101 96 112 86 114 50 120 14 114 4 112 12 101Z\" fill=\"".concat(RED, "\" stroke=\"").concat(RED2, "\" stroke-width=\"2\"/><path d=\"M22 106Q50 99 78 106\" fill=\"none\" stroke=\"#F6BA34\" stroke-width=\"2\" stroke-dasharray=\"4 4\"/></g>");
    var puff = ah > 0 && t > 2.4 ? (function (u) { return "<path d=\"M0 3C-7-3-5-9 0-5 5-9 7-3 0 3Z\" fill=\"#F2A9B5\" opacity=\"".concat(clamp(1.4 - u, 0, 1), "\" transform=\"").concat(tr(80 + u * 9, 30 - u * 30, 10 + W(u, 1, 8), .7 + u * .7), "\"/>"); })(t - 2.4) : '';
    return draw(mix(mix({}, d), { y: d.y - 3, sy: d.sy * (1 + W(t, .42, .012)), head: { r: -s * 4 + ah * W(t, .45, 3), y: s * -1.5 }, ear: W(t, .42, .5), eyes: s > .4 || ah > .3 ? 'calm' : 'open', py: 1.6, blink: blink(t, .8), mouth: ah > .3 ? 'smile' : 'small', cheek: 1 + ah * .3 + s * .25, L: [37, cy + 3, 9], R: [63, cy + 3, -9], Lf: 1, Rf: 1, front: cup, fl: [-6, 1, -18], fr: [6, 1, 18], world: cushion, over: st + puff }));
},
/* ---- new best run ---- */
record: function (t) {
    var d = drop(t, .36), c = K(t, [.5, 0], [.85, 1], [1.0, 0, 'in']), a = on(t, 1, 2.2) ? (t - 1) / 1.2 : 0, j = K(t, [.98, 0], [1.3, 1, 'out'], [1.8, .86], [2.2, 0, 'in']), ld = K(t, [2.2, 0], [2.29, 1, 'out'], [2.55, 0]), fl = t > 2.5 ? K(t, [2.5, 0], [2.75, 1, 'back']) : 0, ch = on(t, .5, 1) ? W(t, 15, 1.2) : 0, glow = K(t, [.5, 0], [1.0, .8], [1.15, 1], [3.6, .75]);
    var aura = "<g transform=\"translate(50 ".concat(52 - j * 40, ") scale(").concat((.72 + glow * .42) * (1 + W(t, 7, .03)), ") rotate(").concat(t * 26, ")\" opacity=\"").concat(glow * .9, "\"><path d=\"").concat(times(16, function (i) { var r = i % 2 ? 45 : 62, q = i / 16 * Math.PI * 2; return (i ? 'L' : 'M') + (Math.cos(q) * r).toFixed(1) + ' ' + (Math.sin(q) * r).toFixed(1); }).join(''), "Z\" fill=\"#fff\" opacity=\".55\" stroke=\"#fff\" stroke-width=\"7\" stroke-linejoin=\"round\"/></g>");
    var bolt = function (x, y, s, r, o) { return "<path d=\"M4-20-9 3H-1L-5 20 10-5H2Z\" transform=\"".concat(tr(x, y, r, s), "\" fill=\"#FFC93C\" stroke=\"#fff\" stroke-width=\"2.4\" stroke-linejoin=\"round\" opacity=\"").concat(o, "\"/>"); };
    var fz = function (i) { return Math.sin(t * 19 + i * 2.1) > -.35 ? 1 : .25; };
    return draw(mix(mix({}, d), { x: ch, y: d.y - j * 42, sx: d.sx * (1 + c * .13 + ld * .13 - j * .03), sy: d.sy * (1 - c * .2 - ld * .2 + j * .04), rot: j * 4 + fl * -2, head: { r: j * -8 + fl * W(t, 1, 3) }, eyes: c > .3 ? 'squint' : t > 1 ? (fl > .5 ? 'smile' : 'star') : 'open', tw: W(t, 2.4, 1), mouth: c > .3 ? 'grit' : 'open', L: fl ? [17 - fl * 3, 86 - fl * 32, -3 - fl * 9] : [17 + c * 10 + j * 6, 86 - c * 8 - j * 2, -3 - j * 9], R: fl ? [83 + fl * 3, 86 - fl * 32, 3 + fl * 9] : [83 - c * 10 + j * 8, 86 - c * 8 - j * 56, 3 + j * 2], fl: [-j * 5, j * -3, j * 26], fr: [j * 6, j * 2, -j * 22], world: aura + (t > .95 ? bolt(-14, 34, 1.05 + fl * .1, -14, fz(0)) + bolt(114, 30, 1.05 + fl * .1, 16, fz(1)) + bolt(-24, 80, .7, -24, fz(2)) + bolt(124, 78, .7, 22, fz(3)) : '') }));
},
/* ---- a test that did not pass: encouragement, never a celebration ---- */
encourage: function (t) { return draw({ head: { r: -6 }, eyes: 'smile', mouth: 'smile', R: [92, 44 + W(t, 1.2, 2), -4], L: [17, 86, -3] }); },
/* ---- inside the lesson ---- */
half: function (t) {
    var b = t * 2.1, s = Math.sin(b * Math.PI);
    var f = W(t, 1.5, 3);
    var flag = "<path d=\"M88 74L98-4\" stroke=\"#8A5A2B\" stroke-width=\"3.6\" stroke-linecap=\"round\"/><path d=\"M97.6-3Q112 ".concat(-9 + f, " 124 ").concat(-1 - f, " L121 ").concat(22 - f, "Q108 ").concat(16 + f, " 94.6 23Z\" fill=\"").concat(RED, "\" stroke=\"").concat(RED2, "\" stroke-width=\"1.6\" stroke-linejoin=\"round\"/><path d=\"M104 6.4L100.5 6.4L100.1 9.7Q104.8 8.7 104.8 11.3Q104.8 14.1 99.9 13.4\" fill=\"none\" stroke=\"#fff\" stroke-width=\"1.7\" stroke-linecap=\"round\" stroke-linejoin=\"round\" transform=\"rotate(6 109 10)\"/><ellipse cx=\"109\" cy=\"10\" rx=\"2.1\" ry=\"3.7\" fill=\"none\" stroke=\"#fff\" stroke-width=\"1.7\" stroke-linecap=\"round\" stroke-linejoin=\"round\" transform=\"rotate(6 109 10)\"/><path d=\"M118 6.3L113.9 13.7\" fill=\"none\" stroke=\"#fff\" stroke-width=\"1.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\" transform=\"rotate(6 109 10)\"/><ellipse cx=\"113.9\" cy=\"7.5\" rx=\"1\" ry=\"1.1\" fill=\"none\" stroke=\"#fff\" stroke-width=\"1.2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" transform=\"rotate(6 109 10)\"/><ellipse cx=\"118\" cy=\"12.5\" rx=\"1\" ry=\"1.1\" fill=\"none\" stroke=\"#fff\" stroke-width=\"1.2\" stroke-linecap=\"round\" stroke-linejoin=\"round\" transform=\"rotate(6 109 10)\"/>");
    return draw({ y: -Math.abs(s) * 4, rot: s * 3, head: { r: -s * 4 }, eyes: 'smile', mouth: 'open', jaw: .85 + Math.abs(s) * .25, L: [17 + s * 7, 86 - Math.abs(s) * 8, -6], R: [90, 58, -6], Rf: 1, front: flag, fl: [0, -7 * clamp(s, 0, 1), -14 * clamp(s, 0, 1)], fr: [0, -7 * clamp(-s, 0, 1), 14 * clamp(-s, 0, 1)], mid: scarf(t, .15) });
},
stay: function (t) { var r = W(t, .55, 2.4); return draw({ rot: r, head: { r: 8 + r, y: 1 }, ear: 2.4, eyes: 'wide', px: -.4, py: -1.2, brow: -1.2, lift: .4, blink: blink(t, 1.3, 2.7), mouth: 'plead', cheek: 1.15, L: [44, 76 + W(t, 1.1, 1.4), -9], R: [56, 76 + W(t, 1.1, 1.4), 9], Lf: 1, Rf: 1, fl: [4, 0, 6], fr: [-4, 0, -6] }); }
};

/* The frame shown under reduced motion; every other scene rests at 2.9 s. */
var REST = { flight: 2.4, drum: 3.05, record: 1.55, kick: 1.12 };
global.HSKPandaResults = {
    names: Object.keys(S), box: "-45 -50 190 170", seconds: 7,
    rest: function (name) { return REST[name] || 2.9; },
    frame: function (name, t) { return S[name](t); }
};
if (global.HSKPandaScenes && global.HSKPandaScenes.add) global.HSKPandaScenes.add(S);
})(window);
