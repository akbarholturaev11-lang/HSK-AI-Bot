/* The streak journey: one module for the Telegram Mini App and the learner PWA
 * (openspec/changes/course-streak-journey).
 *
 * course-v3.html loads it only when the verified map has `streak_journey`;
 * without that the streak is exactly as it was. The steps of a lesson's end
 * stand on the stage of course-moments.js (`HSKMoments.kit`); the window and the
 * course card are drawn here. The server counts the lessons, the days, the goal
 * and the ten minutes: this file only shows them.
 */
(function (root) {
  "use strict";
  if (!root || root.HskStreak) return;
  var doc = root.document;
  var COMEBACK_KEY = /^comeback:\d{4}-\d{2}-\d{2}$/;
  var page = null, sheet = null, opener = null, ticker = 0;
  var months = {}, monthOwner = null, asked = null, loading = "", failed = "", picked = 0, saving = false;

  function $(selector, from) { return (from || doc).querySelector(selector); }
  function esc(value) { return root.esc(value == null ? "" : value); }
  function kit() { return root.HSKMoments && root.HSKMoments.kit; }
  function progress() { return root.MAP && root.MAP.progress || {}; }
  /* The seconds of the double XP count from the moment this phone got them. */
  function view() {
    var j = progress().streak_journey;
    if (j && !j.at) j.at = Date.now();
    return j || null;
  }
  function shown() { return !!(view() && kit()); }

  /* ---------- copy: localization/ui/<language>/course.json, streakJourney ---------- */
  /* [one|few|many] is a Russian word that changes with {n}. */
  function forms(text, n) {
    return text.replace(/\[([^\]]*)\]/g, function (_, list) {
      var one = n % 10 === 1 && n % 100 !== 11, few = n % 10 > 1 && n % 10 < 5 && (n % 100 < 12 || n % 100 > 14);
      return list.split("|")[one ? 0 : few ? 1 : 2];
    });
  }
  function msg(key, values) {
    var text = root.courseMessage("streakJourney." + key, "");
    if (values && "n" in values) text = forms(text, values.n);
    Object.keys(values || {}).forEach(function (name) { text = text.split("{" + name + "}").join(values[name]); });
    return text;
  }
  function old(key) { return root.courseMessage("pwaProgress." + key, ""); }
  function days(n) { return n + " " + forms("[" + [old("dayOne"), old("dayFew"), old("dayMany")].join("|") + "]", n); }
  function left(e) {
    return msg("lessonsLeft", { n: e.need - e.done }) + ", " + (e.days_left > 1 ? msg("daysLeft", { n: e.days_left }) : msg("lastDay"));
  }

  /* ---------- drawings: the canonical Panda (hsk-character-pack.js), the rest is ours ---------- */
  var DEAD = ["#C3CDE4", "#9FB0D4", "#E4EAF6"], PALE = ["#F6DFB2", "#F3D49B", "#FFF3DA"], LIT = ["#FFC21A", "#FF7A1A", "#FFE99A"];
  /* The flame has the colour of the last goal behind the learner. */
  function stageOf(n) {
    var reached = kit().goalList.filter(function (goal) { return goal <= n; });
    return reached.length ? reached[reached.length - 1] : LIT;
  }
  function flame(stage) { return kit().flame(stage); }
  function rig(a, b) { return root.HSKCharacters ? root.HSKCharacters.pandaRig(a, b) : ""; }
  function pal(top, mid, deep, ped, ink, soft) { return { top: top, mid: mid, deep: deep, ped: ped, ink: ink, soft: soft }; }
  var PAL = {
    night: pal("#1B3A78", "#6C8CC6", "#10285A", "#3E6BC4", "#873800", "#FFEFD6"),
    dusk: pal("#5A3F8E", "#D79AA6", "#35255F", "#8A72C4", "#873800", "#FFEFD6"),
    warm: pal("#FFB347", "#FFE3BC", "#C96F00", "#FFAB33", "#873800", "#FFEFD6"),
    violet: pal("#7C5CD6", "#DAD0F6", "#5A3FB0", "#9479E2", "#4A3295", "#EFEAFC"),
    sky: pal("#3FA9E0", "#CBE9F8", "#2380B3", "#6CC2EC", "#1D5F8C", "#E6F5FD"),
    gold: pal("#E9A916", "#F7E2A4", "#B98207", "#F2C03F", "#725000", "#FAF0D3"),
    year: pal("#1B3A78", "#7D9AD2", "#10285A", "#3E6BC4", "#1B3A78", "#E8F2FA")
  };
  /* Behind each new flame a colour that is not its own. */
  var BEHIND = { 7: "sky", 14: "violet", 30: "gold", 50: "violet", 75: "gold", 100: "warm", 150: "violet", 200: "warm", 250: "sky", 300: "sky", 365: "year" };
  var TICK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
  function line(d, width) {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="' + (width || 2.6) + '" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + d + "</svg>";
  }
  var DROP = '<svg viewBox="0 0 38 44" aria-hidden="true"><g fill="#2E9BE6"><circle cx="19" cy="19" r="18"/><rect x="6.500" y="24" width="8" height="15" rx="4"/><rect x="15" y="26" width="8" height="18" rx="4"/><rect x="23.500" y="24" width="8" height="14" rx="4"/></g>'
    + '<circle cx="19" cy="19" r="13.500" fill="#4DB2F0"/><path d="M9.500 16a10 10 0 0 1 6-6.500" fill="none" stroke="#fff" stroke-width="2.600" stroke-linecap="round" opacity=".7"/></svg>';
  var CLOCK = '<svg viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="19" fill="#fff" stroke="#FF9600" stroke-width="7"/><path d="M24 25L15 17" stroke="#FF9600" stroke-width="6" stroke-linecap="round"/></svg>';
  var DONE = '<svg viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="22" fill="#FF9600"/><path d="M14 25l7 7 13-15" fill="none" stroke="#fff" stroke-width="5.500" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  function leaf(n) {
    return '<svg viewBox="0 0 42 44" aria-hidden="true"><path d="M12 3v7M30 3v7" stroke="#C96F00" stroke-width="4" stroke-linecap="round"/><rect x="2.500" y="7" width="37" height="34" rx="9" fill="' + (n ? "#fff" : "#FF9600") + '" stroke="#FF9600" stroke-width="3.400"/>'
      + (n ? '<rect x="4" y="8.600" width="34" height="9" rx="4" fill="#E04A40"/><text x="21" y="34.600" text-anchor="middle" font-size="' + (n > 99 ? 13 : 16) + '" font-weight="900" fill="#7A3300">' + n + "</text>"
        : '<path d="M13 25l6 6 11-12" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>') + "</svg>";
  }

  /* ---------- a step on the lesson's last screen ---------- */
  function scene(colours, panda, stage, words, cold) {
    var h = kit().hero({ pal: colours, panda: panda });
    return {
      vars: h.vars, calm: h.calm,
      html: h.html.replace('class="mo-st-hero"', 'class="mo-st-hero stk-scene"').replace(/<\/div><\/div>$/,
        '<div class="stk-big' + (cold ? " cold" : "") + '">' + flame(stage) + '</div><div class="stk-say">' + esc(words) + "</div></div></div>")
        + '<p class="stk-heard" aria-live="polite">' + esc(words) + "</p>"
    };
  }
  function box(h, name, body) {
    return '<div class="mo mo-hy lit ' + name + (h.calm ? " calm" : "") + '" data-hy="' + name + '" style="' + h.vars + '">' + h.html + body + "</div>";
  }
  function count(from, to) { return '<div class="mo-count"><i>' + from + "</i><i>" + to + "</i></div>"; }
  function on(node, name) { if (node) node.classList.add(name || "in"); }
  function ready(label, go, share) {
    if (share) kit().share();
    kit().button(label, go);
    try { kit().el("lu-cta").focus({ preventScroll: true }); } catch (e) {}
  }
  function sharing(n) { return kit().fill(kit().copy().shareDay, { n: n, label: kit().label(n) }); }

  /* Study from anywhere: the first lesson of a beginner is Starter 0. */
  function study() {
    if (root.foundationMustComeFirst()) root.startFoundationFromMap(true);
    else root.App.goCurrentLesson();
  }
  /* After the lesson's own endings (an advert, a rank): the next lesson, when nothing else has opened. */
  function studyWhenFree(since) {
    if (Date.now() - since > 120000) return;
    if (root.SCREEN !== "course" || root.NavBack.blocked()) { root.setTimeout(function () { studyWhenFree(since); }, 250); return; }
    if (!root.NavBack.top()) study();
  }

  /* The lost streak: how many lessons are done and how many are left. */
  function earn(way, streak) {
    var e = shown() && view().earnback, K = kit();
    if (!e || !(e.done > 0) || e.done >= e.need) return false;
    var last = e.need - e.done === 1;
    var h = scene(last ? PAL.dusk : PAL.night, last ? rig("proud", "correct") : rig("idle", "idle"), DEAD, msg(last ? "almost" : "dont"), true);
    var circles = "";
    for (var i = 0; i < e.need; i++) circles += '<span class="' + (i < e.done ? "on" : "") + (i === e.done - 1 ? " new" : "") + '">' + flame(i < e.done ? ["#fff", "#fff", "#FF9600"] : ["#fff", "#fff", "#EDE6DA"]) + "</span>";
    var node = K.stage({ kind: "earnback", key: null }, { done: way.later, source: streak }, box(h, "stk-earn",
      '<div class="mo-count"><i>' + e.lost + '</i></div><div class="mo-label in">' + esc(msg("lost", { n: e.lost })) + '</div><div class="stk-three" aria-hidden="true">' + circles
      + '</div><p class="mo-line in stk-left">' + esc(left(e)) + '</p><button type="button" class="stk-later">' + esc(K.copy().later) + "</button>"), true);
    if (!node) return false;
    $(".stk-later", node).addEventListener("click", function () { K.finish(null); });
    ready(msg("start"), function () {
      K.open().done = way.go;
      K.finish(null);
      if (way.home) studyWhenFree(Date.now());
    });
    K.later(function () { on($(".new", node), "pop"); K.cue("stoke", "med", [587, 880]); }, 700);
    return true;
  }

  /* The streak is back: the flame catches, the count goes on from the lost days, the missed ones are ticked. */
  function regained(moment, ctx) {
    var K = kit(), n = Number(moment.streak), back = moment.returned || [];
    if (!shown()) return false;
    var h = scene(PAL.warm, rig("correct", "streak"), DEAD, msg("back"), true);
    var from = Number(ctx.source && ctx.source.prev) || Math.max(0, n - Number(moment.lost || 0));
    var node = K.stage(moment, { done: ctx.done, source: ctx.source, shareText: sharing(n) }, box(h, "stk-won",
      count(from, n) + '<div class="mo-label">' + esc(K.label(n)) + '</div><div class="mo-week">' + K.week(ctx.source) + "</div>"), true);
    if (!node) return false;
    var dates = root.weekCalendarMeta(ctx.source).dates, dots = node.querySelectorAll(".mo-dot"), ticks = [];
    dates.forEach(function (day, i) {
      if (back.indexOf(day) < 0 || !dots[i] || dots[i].classList.contains("on")) return;
      dots[i].className = "mo-dot stk-back";
      dots[i].innerHTML = TICK;
      ticks.push(dots[i]);
    });
    K.bonus(K.el("lu-stage"));
    K.el("levelup").classList.add("mo-nocta");
    K.cue("regain", "heavy", [392, 523, 659, 1047]);
    K.later(function () { var big = $(".stk-big", node); big.innerHTML = flame(stageOf(n)); big.classList.remove("cold"); on(big, "catch"); }, 420);
    K.later(function () { on($(".mo-count", node), "roll"); }, 450);
    K.later(function () { on($(".mo-label", node)); on($(".mo-week", node)); }, 620);
    ticks.forEach(function (dot, i) { K.later(function () { on(dot, "in"); }, [780, 942][i] || 1034 + (i - 2) * 92); });
    K.later(function () { var dot = $(".mo-dot.today", node); on(dot, "on"); on(dot, "pop"); K.cue("today", "light", [784, 1046]); }, 1750);
    K.later(function () {
      K.el("levelup").classList.remove("mo-nocta");
      ready(K.copy().back, function () { K.finish("close"); }, true);
    }, 2050);
    return true;
  }

  /* A goal is behind the learner: the finger throws the flame up and it lands in its new colour. */
  function renew(moment, ctx) {
    var K = kit(), n = Number(moment.streak), choices = moment.goal && moment.goal.choices || [];
    if (!shown() || n < K.goalList[0]) return false;
    var now = stageOf(n), before = K.goalList[K.goalList.indexOf(now) - 1] || LIT, up = false, start = null;
    var h = scene(PAL.warm, rig("idle", "surprise"), before, K.copy().reached);
    var node = K.stage(moment, {
      done: ctx.done, source: ctx.source, shareText: sharing(n),
      pick: '<span class="stk-pick">' + esc(msg("pick")) + "</span>"
    }, box(h, "stk-renew", count(Math.max(0, n - 1), n) + '<div class="mo-label in">' + esc(K.label(n)) + "</div>"
      + (Number(moment.xp) > 0 ? '<div class="mo-xp in">+' + Number(moment.xp) + " XP</div>" : "")
      + '<div class="stk-up" role="button" tabindex="0">' + esc(K.copy().swipe) + line('<path d="M6 12l6-6 6 6M6 19l6-6 6 6"/>', 3.4) + "</div>"), true);
    if (!node) return false;
    var big = $(".stk-big", node), stage = K.el("lu-stage");
    K.el("levelup").classList.add("mo-nocta");
    K.bonus(stage);
    on($(".mo-count", node), "roll");
    K.haptic("light");
    if (typeof root.loadCues === "function") root.loadCues();
    function throwUp() {
      if (up) return;
      up = true;
      big.style.transform = "";
      on(node, "soar");
      var hint = $(".stk-up", node);
      hint.removeAttribute("tabindex");
      if (!K.calm()) K.cue("soar", "light");
      K.later(land, 880);
    }
    function land() {
      var next = PAL[BEHIND[now]] || PAL.violet, last = now === 365 && !choices.length;
      node.setAttribute("style", K.hero({ pal: next, panda: "" }).vars);
      node.classList.remove("soar");
      on(node, "landed");
      big.innerHTML = flame(now);
      if (!K.calm()) big.insertAdjacentHTML("afterend", '<div class="stk-flash"></div><div class="stk-burst">' + new Array(13).join("<i></i>") + "</div>");
      $(".stk-up", node).remove();
      var words = last ? msg("year") : choices.length ? msg("evolved") : K.copy().reached;
      $(".mo-st-pd", node).innerHTML = rig("correct", last ? "trophy" : "streak");
      $(".stk-say", node).textContent = $(".stk-heard", node).textContent = words;
      if (root.courseStrip) root.courseStrip();
      K.cue("evolve", "heavy", [392, 523, 659, 784, 1047]);
      K.later(function () {
        K.el("levelup").classList.remove("mo-nocta");
        ready(choices.length ? K.copy().nextGoal : K.copy().back, choices.length ? K.goals : function () { K.finish("close"); }, true);
      }, 1000);
    }
    node.addEventListener("pointerdown", function (event) { if (!up) start = event.clientY; });
    node.addEventListener("pointermove", function (event) {
      if (start !== null && !up) big.style.transform = "translateY(" + Math.max(-60, Math.min(0, event.clientY - start)) + "px)";
    });
    node.addEventListener("pointerup", function (event) {
      if (start === null) return;
      var far = event.clientY - start;
      start = null;
      if (far <= -48) throwUp(); else big.style.transform = "";
    });
    node.addEventListener("pointercancel", function () { start = null; if (!up) big.style.transform = ""; });
    $(".stk-up", node).addEventListener("click", throwUp);
    big.addEventListener("click", throwUp);
    $(".stk-up", node).addEventListener("keydown", function (event) {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); throwUp(); }
    });
    try { $(".stk-up", node).focus({ preventScroll: true }); } catch (e) {}
    return true;
  }

  /* ---------- the course: the lost streak, the ten minutes, the return ---------- */
  function boostLeft() {
    var boost = view() && view().boost;
    return boost && boost.seconds_left ? Math.floor(boost.seconds_left - (Date.now() - view().at) / 1000) : 0;
  }
  function clock(seconds) { return msg("clock", { m: Math.floor(seconds / 60), s: seconds % 60 }); }
  function lostCard(e) {
    return '<span class="ic">' + flame(DEAD) + '</span><span class="tx"><b>' + esc(msg("card", { n: e.lost })) + "</b><small>" + esc(left(e)) + '</small><span class="go">' + esc(msg("start")) + "</span></span>";
  }
  function refresh() {
    var dock = $("#s-course .stk-dock"), seconds = boostLeft(), e = shown() && !root.foundationMustComeFirst() && view().earnback, html = "";
    if (dock) {
      if (shown() && seconds > 0) html += '<div class="stk-boost"><i>2×</i><span>XP</span><em role="timer">' + esc(clock(seconds)) + "</em></div>";
      if (e) html += '<button type="button" class="stk-card" onclick="HskStreak.study()">' + lostCard(e) + "</button>";
      dock.innerHTML = html;
    }
    root.clearInterval(ticker);
    if (seconds > 0) ticker = root.setInterval(function () {
      var now = boostLeft(), text = $("#s-course .stk-boost em");
      if (now <= 0) { root.clearInterval(ticker); refresh(); } else if (text) text.textContent = clock(now);
    }, 1000);
    if (page) { if (shown()) draw(); else close(); }
  }
  /* Once on the day the learner is back after a long pause. */
  function welcome() {
    var moment = progress().moment, boost = shown() && view().boost, K = kit();
    if (!boost || boost.seconds_left || !moment || moment.kind !== "comeback" || !COMEBACK_KEY.test(moment.key) || K.handled(moment.key)) return false;
    K.handle(moment.key);
    K.report(moment.key, "shown");
    var guide = root.HSKCharacters ? root.HSKCharacters.pandaWardrobe("guide", "wave", false) : "", h = K.hero({ pal: PAL.warm, panda: guide });
    root.App.openSheet('<div class="stk-hello"><div class="mo-hy' + (h.calm ? " calm" : "") + '" style="' + h.vars + '">' + h.html + '<span class="stk-say">' + esc(K.copy().comeback) + '</span><span class="stk-x2" aria-hidden="true">2×</span></div><h2>'
      + esc(msg("boost", { n: boost.minutes })) + '</h2><button type="button" class="stk-main" onclick="HskStreak.begin()">' + esc(msg("start")) + "</button></div>");
    K.cue("twice", "med", [523, 659, 1047, 1568]);
    return true;
  }
  function begin() {
    var moment = progress().moment;
    if (moment && moment.kind === "comeback") kit().report(moment.key, "done");
    root.App.closeSheet();
    root.setTimeout(study, 60);
  }

  /* ---------- the streak window ---------- */
  function iso(day) { return day.toISOString().slice(0, 10); }
  function dateOf(text) { return new Date(text + "T00:00:00Z"); }
  function shift(month, step) { var d = dateOf(month + "-01"); d.setUTCMonth(d.getUTCMonth() + step); return iso(d).slice(0, 7); }
  function monthName(month) { return kit().copy().story.months[Number(month.slice(5)) - 1] + " " + month.slice(0, 4); }
  function today() { return String(progress().local_date || iso(new Date())); }
  function studiedToday() { return (progress().week_activity_dates || []).indexOf(today()) >= 0; }
  function known(month) {
    var saved = months[month], p = progress(), days = saved || { studied: [], covered: [], first_month: month }, box = p.streak_freezes || {};
    /* This week is on the map already, so the window never opens empty. */
    return saved ? days : { studied: (p.week_activity_dates || []).slice(), covered: (box.days || []).map(function (d) { return { date: d, kind: "freeze" }; }), first_month: month };
  }
  function calendar() {
    var month = asked, first = dateOf(month + "-01"), size = new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + 1, 0)).getUTCDate();
    var data = known(month), kept = {}, day = today(), pad = (first.getUTCDay() + 6) % 7, cells = "";
    data.studied.forEach(function (d) { kept[d] = "study"; });
    data.covered.forEach(function (d) { if (!kept[d.date]) kept[d.date] = d.kind === "freeze" ? "freeze" : "back"; });
    if (studiedToday()) kept[day] = "study";
    var key = function (d) { return month + "-" + ("0" + d).slice(-2); };
    for (var d = 1; d <= size; d++) {
      var at = key(d), kind = kept[at], week = (pad + d - 1) % 7, cls = [], says = kind === "study" ? old("legendYes") : kind === "freeze" ? msg("kept") : kind === "back" ? msg("returned") : at > day ? old("legendFuture") : old("legendNo");
      if (kind) {
        cls.push("r");
        if (week === 0 || d === 1 || !kept[key(d - 1)]) cls.push("a");
        if (week === 6 || d === size || !kept[key(d + 1)]) cls.push("z");
        if (kind === "freeze") cls.push("f"); else if (kind === "back") cls.push("b");
      }
      if (at === day) { cls.push(kind === "study" ? "t" : "n"); says = old("legendToday") + " · " + (kind ? says : old("legendNo")); }
      cells += '<s class="' + cls.join(" ") + '" role="img" aria-label="' + esc(d + " " + monthName(month) + " · " + says) + '"><span>' + (kind === "freeze" && at !== day ? DROP : "") + "<em>" + d + "</em></span></s>";
    }
    var names = root.pl().calDays || [], back = month > data.first_month, on = month < day.slice(0, 7);
    return '<div class="stk-m"><button type="button" data-stk="previous" aria-label="' + esc(msg("previous")) + '"' + (back ? "" : " disabled") + ">" + line('<path d="M15 5l-7 7 7 7"/>') + '</button><b aria-live="polite">' + esc(monthName(month))
      + '</b><button type="button" data-stk="next" aria-label="' + esc(msg("next")) + '"' + (on ? "" : " disabled") + ">" + line('<path d="M9 5l7 7-7 7"/>') + '</button></div><div class="stk-g">'
      + names.map(function (name) { return '<i aria-hidden="true">' + esc(name) + "</i>"; }).join("") + new Array(pad + 1).join("<s></s>") + cells + "</div>"
      + (failed === month ? '<div class="stk-again" role="status"><span>' + esc(old("unavailable")) + '</span><button type="button" data-stk="retry">' + esc(old("retry")) + "</button></div>" : "");
  }
  function load(month) {
    var owner = root.localUserScope();
    if (monthOwner !== owner) { months = {}; monthOwner = owner; }
    if (loading === month) return;
    loading = month;
    failed = "";
    var controller = root.AbortController ? new root.AbortController() : null;
    root.boundedSectionRequest(root._apiPost("/api/v3/streak/month", { month: month }, controller ? { signal: controller.signal } : {}), controller)
      .then(function (answer) { return answer.ok ? answer.json() : Promise.reject(new Error("month")); })
      .then(function (body) { if (monthOwner === owner && root.localUserScope() === owner) months[month] = body.month; })
      .catch(function () { if (monthOwner === owner) failed = month; })
      .then(function () { if (loading === month) loading = ""; if (page && asked === month) drawMonth(); });
  }
  function drawMonth() { var part = page && $(".stk-cal", page); if (part) part.innerHTML = calendar(); }
  function goalHtml(n) {
    var goal = view().goal || {}, target = goal.current > n ? goal.current : 0;
    if (!target && !(goal.choices || []).length) return "";
    return '<div class="stk-h"><h2>' + esc(msg("goal")) + '</h2><button type="button" data-stk="goal">' + esc(msg(target ? "change" : "choose")) + '</button></div><div class="stk-box">'
      + (target ? '<div class="stk-r" role="img" aria-label="' + n + " / " + target + '">' + leaf(0) + '<div class="t"><i style="width:' + Math.max(6, Math.round(n / target * 100)) + '%"></i></div>' + leaf(target) + '</div><div class="stk-w">' + esc(msg("more", { n: target - n })) + "</div>"
        : '<div class="stk-w">' + esc(msg("pick")) + "</div>") + "</div>";
  }
  function draw() {
    var p = progress(), n = Number(p.streak) || 0, best = Math.max(n, Number(p.longest_streak) || 0), e = view().earnback, lit = studiedToday(), box = p.streak_freezes || {};
    var held = doc.activeElement && page.contains(doc.activeElement) && doc.activeElement.dataset.stk; // a fresh answer must not lose the learner's place
    var mode = e ? "dark" : lit ? "on" : "off", scroll = $(".stk-body", page) ? $(".stk-body", page).scrollTop : 0;
    var card = e ? '<button type="button" class="stk-card" data-stk="study">' + lostCard(e) + "</button>"
      : lit ? '<div class="stk-card"><span class="ic">' + DONE + '</span><span class="tx"><b>' + esc(msg("keep", { n: n + 1 })) + "</b></span></div>"
        : '<button type="button" class="stk-card" data-stk="study"><span class="ic">' + CLOCK + '</span><span class="tx"><b>' + esc(msg(n ? "today" : "begin")) + '</b><span class="go">' + esc(msg("start")) + "</span></span></button>";
    page.dataset.mode = mode;
    $(".stk-body", page).innerHTML = '<div class="stk-top"><div class="stk-n"><div><b>' + n + "</b><small>" + esc(root.HSKMoments._daily.label(n)) + '</small></div><span class="fl">' + flame(e ? LIT : lit ? stageOf(n) : n ? PALE : DEAD) + "</span></div>" + card + "</div>"
      + '<div class="stk-h"><h2>' + esc(msg("calendar")) + '</h2></div><div class="stk-box stk-cal">' + calendar() + "</div>" + (e ? "" : goalHtml(n))
      + '<div class="stk-two"><div><span class="i">' + flame(LIT) + "</span><span><b>" + esc(days(best)) + "</b><small>" + esc(msg("record")) + '</small></span></div><div><span class="i">' + DROP + "</span><span><b>" + (Number(box.count) || 0) + " / " + (Number(box.max) || 2) + "</b><small>" + esc(msg("freeze")) + "</small></span></div></div>";
    $(".stk-body", page).scrollTop = scroll;
    held = held && !sheet && $('[data-stk="' + held + '"]:not([disabled])', page);
    if (held) held.focus({ preventScroll: true });
    if (root.courseStrip) root.courseStrip();
  }
  function open() {
    if (page || !shown()) return;
    opener = doc.activeElement;
    asked = today().slice(0, 7);
    page = doc.createElement("section");
    page.id = "streak";
    page.className = "fresh";
    page.setAttribute("aria-labelledby", "stk-title");
    page.innerHTML = '<div class="stk-bar"><button type="button" data-stk="close" aria-label="' + esc(old("back")) + '">' + line('<path d="M5 5l14 14M19 5L5 19"/>') + '</button><h1 id="stk-title" tabindex="-1">' + esc(msg("title")) + '</h1><button type="button" data-stk="share" aria-label="' + esc(kit().copy().share) + '">'
      + line('<path d="M12 15V4M7.500 8.500L12 4l4.500 4.500M5 12v7h14v-7"/>') + '</button></div><div class="stk-body"></div>';
    page.addEventListener("click", press);
    doc.body.appendChild(page);
    cover(true);
    draw();
    load(asked);
    kit().haptic("light");
    $("#stk-title", page).focus({ preventScroll: true });
    root.setTimeout(function () { if (page) page.classList.remove("fresh"); }, 1700);
  }
  function cover(yes) {
    var wrap = $(".wrap");
    if (wrap) wrap.inert = yes;
    doc.documentElement.classList.toggle("p45-detail-open", yes);
    doc.removeEventListener("keydown", onKey);
    if (yes) doc.addEventListener("keydown", onKey);
    root.NavBack.sync();
    if (root.courseStrip) root.courseStrip();
  }
  function onKey(event) {
    if (event.key === "Escape") { event.preventDefault(); root.NavBack.goBack(); return; }
    if (event.key !== "Tab") return;
    var all = Array.prototype.slice.call((sheet || page).querySelectorAll("button:not([disabled])")), at = all.indexOf(doc.activeElement);
    if (!all.length) return;
    if (at < 0 || (event.shiftKey ? at === 0 : at === all.length - 1)) { event.preventDefault(); all[event.shiftKey ? all.length - 1 : 0].focus(); }
  }
  /* One step back: the goals, then the window. */
  function close() {
    if (sheet) { shut(); return; }
    if (!page) return;
    page.remove();
    page = null;
    cover(false);
    var target = opener && opener.isConnected && opener !== doc.body ? opener : $('#s-course [data-progress="streak"]');
    if (target) target.focus({ preventScroll: true });
  }
  function shut() {
    if (!sheet) return;
    sheet.remove();
    sheet = null;
    var link = $('[data-stk="goal"]', page);
    if (link) link.focus({ preventScroll: true });
    root.NavBack.sync();
    if (root.courseStrip) root.courseStrip();
  }
  function goals() {
    var goal = view().goal, c = kit().copy();
    picked = goal.choices.indexOf(goal.current) >= 0 ? goal.current : 0;
    sheet = doc.createElement("div");
    sheet.className = "stk-goals";
    sheet.innerHTML = '<div class="in" role="dialog" aria-modal="true" aria-labelledby="stk-pick"><h2 id="stk-pick">' + esc(msg("pick")) + '</h2><div role="radiogroup" aria-labelledby="stk-pick">'
      + goal.choices.map(function (n) {
        return '<button type="button" class="o" role="radio" data-stk="pick" data-n="' + n + '" aria-checked="' + (n === picked) + '"><span class="i">' + flame(n) + "</span><span>" + esc(days(n)) + "</span><small>+" + Number(goal.xp[String(n)]) + " XP</small></button>";
      }).join("") + '</div><div class="e" role="status"></div><button type="button" class="stk-main" data-stk="save"' + (picked ? "" : " disabled") + ">" + esc(c.cta) + "</button></div>";
    page.appendChild(sheet);
    root.NavBack.sync();
    if (root.courseStrip) root.courseStrip();
    ($('[aria-checked="true"]', sheet) || $(".o", sheet)).focus({ preventScroll: true });
  }
  function save() {
    var mine = sheet, map = root.MAP, n = picked, main = $(".stk-main", mine);
    if (!n || saving) return;
    saving = true;
    main.disabled = true;
    $(".e", mine).textContent = "";
    root.savePreferences({ streak_target_days: n }).then(function (answer) {
      if (!answer || !answer.ok || !answer.profile || answer.profile.streak_target_days !== n) throw new Error("goal_rejected");
      if (root.MAP !== map || !shown()) return;
      view().goal.current = n;
      if (map.study_setup) map.study_setup.streak_target_days = n;
      kit().cue("set", "med", [784, 1047]);
      if (sheet === mine) shut();
      if (page) draw();
    }).catch(function () {
      if (sheet !== mine) return;
      $(".e", mine).textContent = kit().copy().error;
      main.disabled = false;
    }).then(function () { saving = false; });
  }
  function press(event) {
    var button = event.target.closest("[data-stk]"), what = button && button.dataset.stk;
    if (event.target === sheet && !saving) { shut(); return; }
    if (what === "close") root.NavBack.goBack();
    else if (what === "share") kit().share(sharing(Number(progress().streak) || 0));
    else if (what === "study") { close(); study(); }
    else if (what === "previous" || what === "next") {
      asked = shift(asked, what === "next" ? 1 : -1);
      drawMonth();
      if (!months[asked]) load(asked);
      var again = $('[data-stk="' + what + '"]', page);
      (again.disabled ? $("#stk-title", page) : again).focus({ preventScroll: true });
    } else if (what === "retry") { load(asked); drawMonth(); }
    else if (what === "goal") goals();
    else if (what === "pick" && !saving) {
      picked = Number(button.dataset.n);
      sheet.querySelectorAll(".o").forEach(function (one) { one.setAttribute("aria-checked", String(one === button)); });
      $(".stk-main", sheet).disabled = false;
      kit().cue("tick", "light");
    } else if (what === "save") save();
  }
  /* The colour at the top of the window, for the strip above the page. */
  function top() {
    if (!page) return "";
    var colour = root.getComputedStyle(page).getPropertyValue("--stk-top").trim(); // the bar keeps it while the page under it moves
    if (!sheet) return colour;
    return "#" + [1, 3, 5].map(function (at, i) { // the goals dim the whole window
      return ("0" + Math.round((parseInt(colour.substr(at, 2), 16) + [28, 20, 12][i]) / 2).toString(16)).slice(-2);
    }).join("").toUpperCase();
  }

  root.HskStreak = {
    shown: shown, earn: earn, regained: regained, renew: renew, welcome: welcome, begin: begin, study: study, refresh: refresh,
    open: open, close: close, backTarget: function () { return page; }, top: top, _forms: forms, _stage: function (n) { return stageOf(n); }
  };
})(window);
