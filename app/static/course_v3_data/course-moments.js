/* HSK AI — once-only full-screen moments (ALR-15/16/17).
 *
 * The server decides (app/services/course_moments.py); this module only draws
 * the decision for the Telegram Mini App and the iPhone PWA, which share
 * course-v3.html. Today: the streak "ignition" — the learner swipes up to light
 * the flame on the first day of a new streak — and, when the server asks, the
 * 7/14/30/50 streak goal. The panda is the speaker of every moment.
 *
 * Rules kept here: never before a lesson; at most one moment, drawn on the
 * existing result stage (#levelup, back navigation blocked like any reward);
 * shown once (the server forgets it after the "shown" report, and this page
 * remembers handled keys for the session); every number is real.
 */
(function (root) {
  "use strict";

  var GOALS = [7, 14, 30, 50];
  var SWIPE_PX = 56;
  var KEY = /^ignite:(\d{4})-(\d{2})-(\d{2})$/;
  var STORE = "hsk_moments_handled_v1";

  var COPY = {
    uz: {
      swipe: "Yuqoriga suring — o'qish olovini yoqing!",
      light: "Olovni yoqish",
      day: "kun ketma-ket!",
      first: "Seriya shunday boshlanadi! Har kuni o'qing — olov o'chmaydi.",
      restart: "Olov yana yondi! Bugundan yangi seriya — bu safar uzoqroq boramiz.",
      comeback: "Xush kelibsiz! Olovni qaytadan yoqdik. Har kuni ozgina — va u o'chmaydi.",
      setGoal: "Maqsad qo'yish",
      cont: "Davom etish",
      goalTitle: "Seriyaga maqsad qo'yamiz — jiddiy bo'lsin!",
      goalCta: "Maqsadga!",
      later: "Keyinroq",
      saved: "Kelishdik! {n} kun — har kuni birga.",
      chip: "Maqsad: {n} kun · 1/{n}",
      error: "Saqlanmadi. Yana bir bor urinib ko'ring.",
      days: "{n} kun",
      until: "{date}gacha",
      months: ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"],
      date: "{d}-{m}"
    },
    ru: {
      swipe: "Смахните вверх — зажгите огонь учёбы!",
      light: "Зажечь огонь",
      day: "день в ударе!",
      first: "Так начинается серия! Занимайтесь каждый день — и огонь не погаснет.",
      restart: "Огонь снова горит! С сегодняшнего дня — новая серия, и в этот раз дольше.",
      comeback: "С возвращением! Огонь снова зажжён. Понемногу каждый день — и он не погаснет.",
      setGoal: "Поставить цель",
      cont: "Продолжить",
      goalTitle: "Поставим цель для серии — чтобы всё было всерьёз!",
      goalCta: "Вперёд к цели!",
      later: "Позже",
      saved: "Договорились! {n} дней — каждый день вместе.",
      chip: "Цель: {n} дней · 1/{n}",
      error: "Не сохранилось. Попробуйте ещё раз.",
      days: "{n} дней",
      until: "до {date}",
      months: ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"],
      date: "{d} {m}"
    },
    tj: {
      swipe: "Ба боло кашед — оташи омӯзишро даргиронед!",
      light: "Оташро даргирондан",
      day: "рӯз пайдарпай!",
      first: "Силсила ҳамин тавр оғоз мешавад! Ҳар рӯз хонед — оташ хомӯш намешавад.",
      restart: "Оташ боз фурӯзон шуд! Аз имрӯз силсилаи нав — ин дафъа дуртар меравем.",
      comeback: "Хуш омадед! Оташро аз нав даргиронидем. Ҳар рӯз каме — ва он хомӯш намешавад.",
      setGoal: "Мақсад гузоштан",
      cont: "Идома",
      goalTitle: "Барои силсила мақсад мегузорем — то ҳамааш ҷиддӣ бошад!",
      goalCta: "Ба сӯи мақсад!",
      later: "Баъдтар",
      saved: "Розӣ шудем! {n} рӯз — ҳар рӯз якҷоя.",
      chip: "Мақсад: {n} рӯз · 1/{n}",
      error: "Захира нашуд. Боз як бор кӯшиш кунед.",
      days: "{n} рӯз",
      until: "то {date}",
      months: ["январ", "феврал", "март", "апрел", "май", "июн", "июл", "август", "сентябр", "октябр", "ноябр", "декабр"],
      date: "{d} {m}"
    }
  };

  var CSS = [
    ".mo{position:relative;flex:1;width:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:8px 20px 4px;touch-action:none;-webkit-user-select:none;user-select:none}",
    ".mo-flamebox{position:relative;width:184px;height:184px;transition:transform .2s}",
    /* The layers are sized boxes: `filter` and `transform` make each one the
       containing block of its svg, so an absolute svg in an unsized layer vanishes. */
    ".mo-off,.mo-on{position:absolute;inset:0}",
    ".mo-flamebox svg{width:100%;height:100%;display:block}",
    ".mo-off{filter:grayscale(1) brightness(.6) contrast(.92);transition:opacity .45s}",
    ".mo-on{opacity:0;transform:scale(.35);transform-origin:50% 88%;transition:opacity .25s,transform .65s cubic-bezier(.2,1.5,.4,1)}",
    ".mo.lit .mo-off{opacity:0}.mo.lit .mo-on{opacity:1;transform:scale(1)}",
    ".mo-ember{position:absolute;left:50%;top:66%;width:26px;height:26px;margin:-13px;border-radius:50%;background:radial-gradient(#FFF3D6,#E9A916 55%,rgba(233,169,22,0));animation:moEmber 1.6s ease-in-out infinite}",
    ".mo.lit .mo-ember{display:none}",
    ".mo-glow{position:absolute;inset:-46px;border-radius:50%;background:radial-gradient(closest-side,rgba(233,169,22,.45),rgba(224,74,64,.14) 55%,rgba(0,0,0,0));opacity:0;transition:opacity .6s}",
    ".mo.lit .mo-glow{opacity:1;animation:moGlow 1.9s ease-in-out infinite}",
    ".mo-spark{position:absolute;left:50%;bottom:-150px;width:10px;height:46px;margin-left:-5px;border-radius:6px;background:linear-gradient(#FFF3D6,#E9A916 60%,rgba(224,74,64,0));opacity:0;pointer-events:none}",
    ".mo.firing .mo-spark{animation:moSpark .4s cubic-bezier(.4,0,.2,1) forwards}",
    ".mo-hint{margin-top:30px;font-size:18px;font-weight:600;line-height:1.35;text-align:center;max-width:290px;color:#fff}",
    ".mo-chev{margin-top:12px;color:var(--gold);animation:moChev 1.4s ease-in-out infinite}",
    ".mo.lit .mo-hint,.mo.lit .mo-chev{display:none}",
    ".mo-count{display:none;height:80px;overflow:hidden;font-size:74px;font-weight:800;line-height:80px;color:var(--gold);text-shadow:0 3px 0 rgba(0,0,0,.35);margin-top:4px}",
    ".mo.lit .mo-count{display:block}",
    ".mo-count i{display:block;font-style:normal;transition:transform .6s cubic-bezier(.2,1.4,.4,1) .3s}",
    ".mo.lit .mo-count i{transform:translateY(-80px)}",
    ".mo-label{display:none;font-size:20px;font-weight:600;color:var(--gold)}",
    ".mo-chip{display:none;margin-top:8px;padding:5px 12px;border-radius:999px;background:rgba(233,169,22,.14);color:#F6C75B;font-size:13px;font-weight:600}",
    ".mo-say{display:none;align-items:flex-end;gap:10px;margin-top:18px;max-width:340px;width:100%}",
    ".mo-pd{flex:0 0 72px;width:72px;height:76px}.mo-pd svg{width:100%;height:100%;display:block}",
    ".mo-bubble{position:relative;flex:1;min-height:44px;background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.16);border-radius:16px 16px 16px 4px;padding:11px 13px;font-size:14px;line-height:1.4;color:#fff;text-align:left}",
    ".mo .sk-days{display:none;margin-top:18px}",
    ".mo.lit .mo-label,.mo.lit .mo-chip{display:block;animation:moUp .45s .5s both}",
    ".mo.lit .mo-say{display:flex;animation:moUp .45s .75s both}",
    ".mo.lit .sk-days{display:flex;animation:moUp .45s 1s both}",
    ".mo-goal{justify-content:flex-start;padding-top:20px;overflow-y:auto;touch-action:pan-y}",
    ".mo-goal .mo-say{display:flex;margin-top:0;animation:moUp .4s both}",
    ".mo-gflame{position:relative;width:126px;height:126px;margin:12px auto 12px;transition:transform .5s cubic-bezier(.2,1.5,.4,1)}",
    ".mo-gflame svg{width:100%;height:100%;display:block}",
    ".mo-gflame .mo-glow{opacity:.55}.mo-gflame.max .mo-glow{opacity:1;animation:moGlow 1.4s ease-in-out infinite}",
    ".mo-list{width:100%;max-width:360px;display:flex;flex-direction:column;gap:10px}",
    ".mo-opt{display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;padding:15px 18px;border-radius:15px;border:1.5px solid rgba(255,255,255,.16);background:rgba(255,255,255,.05);color:#fff;font-family:inherit;font-size:16px;font-weight:700;text-align:left;cursor:pointer;transition:border-color .2s,background .2s,box-shadow .2s}",
    ".mo-opt small{font-size:13px;font-weight:500;color:rgba(255,255,255,.62)}",
    ".mo-opt[aria-checked=true]{border-color:var(--gold);background:rgba(233,169,22,.14);box-shadow:0 0 0 3px rgba(233,169,22,.18)}",
    ".mo-opt[aria-checked=true] small{color:#F6C75B}",
    ".mo-opt:disabled{opacity:.55}",
    ".mo-later{margin-top:10px;padding:10px 16px;border:0;background:none;color:rgba(255,255,255,.62);font-family:inherit;font-size:14px;cursor:pointer}",
    ".mo-err{min-height:18px;margin-top:6px;font-size:13px;color:#FFB4AA;text-align:center}",
    ".mo-goal.done .mo-gflame{animation:moBurst .7s cubic-bezier(.2,1.5,.4,1)}",
    "@keyframes moEmber{0%,100%{opacity:.55;transform:scale(.85)}50%{opacity:1;transform:scale(1.15)}}",
    "@keyframes moGlow{0%,100%{transform:scale(1)}50%{transform:scale(1.08)}}",
    "@keyframes moSpark{0%{opacity:0;transform:translateY(0)}20%{opacity:1}100%{opacity:0;transform:translateY(-170px) scaleY(.4)}}",
    "@keyframes moChev{0%,100%{transform:translateY(4px);opacity:.55}50%{transform:translateY(-4px);opacity:1}}",
    "@keyframes moUp{0%{opacity:0;transform:translateY(12px)}100%{opacity:1;transform:none}}",
    "@keyframes moBurst{0%{transform:scale(1)}45%{transform:scale(1.28)}100%{transform:scale(1.12)}}",
    "@media (prefers-reduced-motion:reduce){.mo *{animation:none!important;transition:none!important}}"
  ].join("\n");

  var pending = null;
  var active = null;

  function lang() {
    var value = typeof root.LANG === "string" ? root.LANG : "uz";
    return COPY[value] ? value : "uz";
  }
  function copy() { return COPY[lang()]; }
  function esc(value) {
    return String(value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function fill(text, values) {
    return String(text).replace(/\{(\w+)\}/g, function (_, k) { return values[k] == null ? "" : values[k]; });
  }
  function el(id) { return document.getElementById(id); }
  function calm() { try { return typeof root.fxOff === "function" && root.fxOff(); } catch (e) { return false; } }
  function haptic(kind) { try { if (typeof root.haptic === "function") root.haptic(kind); } catch (e) {} }
  function beep(seq) { try { if (typeof root.beep === "function") root.beep(seq); } catch (e) {} }

  function handled() {
    try { return JSON.parse(root.sessionStorage.getItem(STORE) || "[]"); } catch (e) { return []; }
  }
  function isHandled(key) { return handled().indexOf(key) >= 0; }
  function markHandled(key) {
    try {
      var list = handled().filter(function (k) { return k !== key; }).slice(-9);
      list.push(key);
      root.sessionStorage.setItem(STORE, JSON.stringify(list));
    } catch (e) {}
  }

  function valid(moment) {
    return !!(moment && moment.kind === "ignite" && typeof moment.key === "string" && KEY.test(moment.key));
  }
  function report(key, action, extra) {
    if (typeof root.savePreferences !== "function") return Promise.resolve(null);
    var body = { moment: { key: key, action: action } };
    if (extra) for (var k in extra) body[k] = extra[k];
    return root.savePreferences(body);
  }

  /* Real end date of a goal that starts today with a 1-day streak. */
  function untilLabel(key, days) {
    var m = KEY.exec(key), c = copy();
    if (!m) return "";
    var end = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3] + days - 1));
    return fill(c.until, { date: fill(c.date, { d: end.getUTCDate(), m: c.months[end.getUTCMonth()] }) });
  }

  function ensureStyle() {
    if (document.getElementById("hsk-moments-css")) return;
    var style = document.createElement("style");
    style.id = "hsk-moments-css";
    style.textContent = CSS;
    document.head.appendChild(style);
  }
  function flame() { return typeof root.flameSvg === "function" ? root.flameSvg() : ""; }
  function panda(mood) { return typeof root.pandaChar === "function" ? root.pandaChar(mood) : ""; }
  function days(source) {
    return typeof root.skDaysHtml === "function" ? '<div class="sk-days">' + root.skDaysHtml(1, true, source) + "</div>" : "";
  }

  function setCta(label, handler, disabled) {
    var cta = el("lu-cta");
    cta.removeAttribute("onclick");
    cta.onclick = function (event) { event.stopPropagation(); handler(); };
    cta.disabled = !!disabled;
    cta.innerHTML = '<i class="ti ti-arrow-right"></i> ' + esc(label);
  }

  function typeLine(node, text) {
    if (!node) return;
    if (calm()) { node.textContent = text; return; }
    var i = 0;
    node.textContent = "";
    (function next() {
      if (!node.isConnected) return;
      i += 2;
      node.textContent = text.slice(0, i);
      if (i < text.length) setTimeout(next, 28);
    })();
  }

  function igniteHtml(moment, c) {
    var goal = moment.goal && GOALS.indexOf(moment.goal.current) >= 0 && !moment.ask_goal ? moment.goal.current : 0;
    return '<div class="mo" role="group" aria-label="' + esc(c.swipe) + '">'
      + '<div class="mo-flamebox"><div class="mo-glow"></div>'
      + '<div class="mo-off">' + flame() + '</div><div class="mo-on">' + flame() + "</div>"
      + '<div class="mo-ember"></div><div class="mo-spark"></div></div>'
      + '<p class="mo-hint">' + esc(c.swipe) + "</p>"
      + '<svg class="mo-chev" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 15l6-6 6 6"/></svg>'
      + '<div class="mo-count" aria-live="polite"><i>0</i><i>1</i></div>'
      + '<div class="mo-label">' + esc(c.day) + "</div>"
      + (goal ? '<div class="mo-chip">' + esc(fill(c.chip, { n: goal })) + "</div>" : "")
      + '<div class="mo-say"><div class="mo-pd" aria-hidden="true">' + panda("celebrate") + '</div><div class="mo-bubble"></div></div>'
      + days(active && active.source)
      + "</div>";
  }

  function render(moment, ctx) {
    var ov = el("levelup"), stage = el("lu-stage"), cta = el("lu-cta");
    if (!ov || !stage || !cta) return false;
    ensureStyle();
    markHandled(moment.key);
    pending = null;
    active = { moment: moment, done: ctx.done, source: ctx.source, lit: false, goal: 0, saving: false };
    report(moment.key, "shown");
    var c = copy();
    ov.classList.remove("cine", "flying", "sales-bridge");
    var pd = el("lu-panda");
    if (pd) pd.innerHTML = "";
    stage.innerHTML = igniteHtml(moment, c);
    stage.scrollTop = 0;
    setCta(c.light, ignite);
    ov.classList.add("on");
    bindSwipe(stage.querySelector(".mo"));
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
    return true;
  }

  function bindSwipe(box) {
    if (!box) return;
    var start = null, flameBox = box.querySelector(".mo-flamebox");
    box.addEventListener("pointerdown", function (event) {
      if (active && !active.lit) start = event.clientY;
    });
    box.addEventListener("pointermove", function (event) {
      if (start == null || !flameBox) return;
      var dy = Math.max(-40, Math.min(0, event.clientY - start));
      flameBox.style.transform = "translateY(" + dy + "px)";
    });
    function end(event) {
      if (start == null) return;
      var dy = event.clientY - start;
      start = null;
      if (flameBox) flameBox.style.transform = "";
      if (dy <= -SWIPE_PX) ignite();
    }
    box.addEventListener("pointerup", end);
    box.addEventListener("pointercancel", function () { start = null; if (flameBox) flameBox.style.transform = ""; });
  }

  function ignite() {
    if (!active || active.lit) return;
    active.lit = true;
    var box = el("lu-stage").querySelector(".mo"), c = copy(), moment = active.moment;
    var line = c[moment.trigger] || c.first;
    function light() {
      if (!box || !box.isConnected) return;
      box.classList.remove("firing");
      box.classList.add("lit");
      haptic("heavy");
      beep([392, 523, 659, 784]);
      setTimeout(function () { typeLine(box.querySelector(".mo-bubble"), line); }, calm() ? 0 : 800);
      setCta(moment.ask_goal ? c.setGoal : c.cont, moment.ask_goal ? renderGoal : function () { finish("close"); });
    }
    if (calm()) { light(); return; }
    box.classList.add("firing");
    haptic("light");
    setTimeout(light, 360);
  }

  function renderGoal() {
    if (!active) return;
    var c = copy(), moment = active.moment, stage = el("lu-stage");
    var current = moment.goal && GOALS.indexOf(moment.goal.current) >= 0 ? moment.goal.current : 0;
    stage.innerHTML = '<div class="mo mo-goal lit">'
      + '<div class="mo-say"><div class="mo-pd" aria-hidden="true">' + panda("talk") + '</div><div class="mo-bubble">' + esc(c.goalTitle) + "</div></div>"
      + '<div class="mo-gflame"><div class="mo-glow"></div>' + flame() + "</div>"
      + '<div class="mo-list" role="radiogroup" aria-label="' + esc(c.goalTitle) + '">'
      + GOALS.map(function (n) {
        return '<button type="button" class="mo-opt" role="radio" aria-checked="false" data-goal="' + n + '">'
          + "<span>" + esc(fill(c.days, { n: n })) + "</span><small>" + esc(untilLabel(moment.key, n)) + "</small></button>";
      }).join("")
      + '</div><div class="mo-err" role="status"></div>'
      + '<button type="button" class="mo-later">' + esc(c.later) + "</button></div>";
    stage.scrollTop = 0;
    var box = stage.querySelector(".mo-goal");
    box.querySelectorAll(".mo-opt").forEach(function (button) {
      button.addEventListener("click", function () { choose(Number(button.getAttribute("data-goal"))); });
    });
    box.querySelector(".mo-later").addEventListener("click", function () { if (!active.saving) finish("close"); });
    setCta(c.goalCta, confirm, true);
    if (current) choose(current, true);
  }

  function choose(n, quiet) {
    if (!active || active.saving || GOALS.indexOf(n) < 0) return;
    active.goal = n;
    var box = el("lu-stage").querySelector(".mo-goal");
    box.querySelectorAll(".mo-opt").forEach(function (button) {
      button.setAttribute("aria-checked", String(Number(button.getAttribute("data-goal")) === n));
    });
    var level = GOALS.indexOf(n);
    var gflame = box.querySelector(".mo-gflame");
    gflame.style.transform = "scale(" + [0.82, 0.96, 1.1, 1.24][level] + ")";
    gflame.classList.toggle("max", level === GOALS.length - 1);
    box.querySelector(".mo-err").textContent = "";
    el("lu-cta").disabled = false;
    if (!quiet) haptic("light");
  }

  function confirm() {
    if (!active || active.saving || !active.goal) return;
    var c = copy(), n = active.goal, key = active.moment.key, mine = active;
    var box = el("lu-stage").querySelector(".mo-goal");
    active.saving = true;
    el("lu-cta").disabled = true;
    box.querySelectorAll(".mo-opt,.mo-later").forEach(function (b) { b.disabled = true; });
    report(key, "goal", { streak_target_days: n }).then(function (j) {
      if (!j || !j.ok || !j.profile || j.profile.streak_target_days !== n) throw new Error("goal_rejected");
      if (active !== mine) return;
      if (root.MAP && root.MAP.study_setup) root.MAP.study_setup.streak_target_days = n;
      box.classList.add("done");
      haptic("heavy");
      beep([523, 659, 784, 1046]);
      typeLine(box.querySelector(".mo-bubble"), fill(c.saved, { n: n }));
      active.saving = false;
      setCta(c.cont, function () { finish(null); });
    }).catch(function () {
      if (active !== mine) return;
      active.saving = false;
      box.querySelectorAll(".mo-opt,.mo-later").forEach(function (b) { b.disabled = false; });
      box.querySelector(".mo-err").textContent = c.error;
      el("lu-cta").disabled = false;
    });
  }

  function finish(action) {
    if (!active) return;
    var moment = active.moment, done = active.done;
    active = null;
    if (action) report(moment.key, action);
    var cta = el("lu-cta");
    if (cta) { cta.onclick = null; cta.disabled = false; }
    done();
  }

  function closeOverlay() {
    var ov = el("levelup"), stage = el("lu-stage");
    if (ov) ov.classList.remove("on");
    if (stage) stage.innerHTML = "";
    if (root.NavBack && root.NavBack.sync) root.NavBack.sync();
  }

  function candidate() {
    if (valid(pending) && !isHandled(pending.key)) return pending;
    var fromMap = root.MAP && root.MAP.progress && root.MAP.progress.moment;
    return valid(fromMap) && !isHandled(fromMap.key) ? fromMap : null;
  }

  var api = {
    /* Lesson completion response: remember the server's moment, if any. */
    capture: function (gamification) {
      var moment = gamification && gamification.moment;
      pending = valid(moment) ? moment : null;
    },
    /* Called by showStreakScreen. Draws the ignition in place of that day's
       flame screen and keeps its `next` path; false leaves the old screen. */
    takeOver: function (next, streak) {
      var moment = candidate();
      if (!moment || !streak || Number(streak.now) !== 1) return false;
      var App = root.App;
      return render(moment, {
        source: streak,
        done: function () {
          if (next === "checkpoint" || next === "next") App.openCheckpointNext();
          else App.closeLevelUp();
        }
      });
    },
    /* Course home, idle only: a streak started elsewhere (voice, practice,
       the bot) is still marked once. Never during a lesson or a sheet. */
    home: function () {
      setTimeout(function () {
        var moment = candidate();
        if (!moment || active) return;
        if (root.SCREEN !== "course" || document.visibilityState !== "visible") return;
        var NavBack = root.NavBack;
        if (NavBack && (NavBack.blocked() || NavBack.top())) return;
        render(moment, { source: root.MAP && root.MAP.progress, done: closeOverlay });
      }, 900);
    },
    /* Test seam only: copy keys per language. */
    _copy: COPY
  };

  root.HSKMoments = api;
})(window);
