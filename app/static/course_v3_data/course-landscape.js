/* The wide course screen: one lesson is one painted landscape, and its parts
 * stand on the road through it. One module for the Telegram Mini App and the
 * learner PWA; course-v3.html loads it only from 900px on.
 *
 * It draws nothing of its own about the course. renderCourse() builds the same
 * map as on a phone, and this module places those real buttons on the painting,
 * so access, limits, Pro, the skip test and rewards stay where they were. If it
 * cannot run, the map stays in its column.
 */
(function (root) {
  "use strict";
  if (!root || root.HskCourseLandscape) return;
  var doc = root.document, wide = root.matchMedia("(min-width:1000px),(min-width:900px) and (min-height:480px)");
  /* Where the parts stand, in the painting's own points; the same numbers as
     NODES in scripts/build_course_landscapes.py. */
  var W = 1336, H = 790, ROADS = {
    pagoda: [[150, 664], [280, 596], [412, 662], [556, 574], [700, 646], [826, 560], [956, 628], [1070, 530], [1188, 440]],
    lake: [[148, 652], [282, 590], [416, 640], [556, 566], [694, 618], [832, 690], [964, 622], [1080, 556], [1190, 462]],
    wall: [[146, 618], [276, 680], [410, 610], [548, 664], [684, 582], [818, 646], [950, 566], [1074, 610], [1192, 500]]
  }, SCENES = Object.keys(ROADS);
  /* What the learner looks at. A new current part brings them back to it. */
  var at = { key: "", unit: 0, pick: 0 }, painted = {}, basics = "";

  function $(selector, from) { return (from || doc).querySelector(selector); }
  function all(selector, from) { return Array.prototype.slice.call((from || doc).querySelectorAll(selector)); }
  function esc(value) { return root.esc(value == null ? "" : value); }
  function msg(key, n) { return root.courseMessage(key, "").replace("{n}", n); }
  function units() { return root.MAP && root.MAP.units || []; }
  function icon(name) { return '<i class="ti ti-' + name + '" aria-hidden="true"></i>'; }
  /* Not in the icon font's learner subset. */
  var CELLS = '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/></svg>';
  function course() { return $("#s-course>.cleft.cl"); }
  function number(unit) { return Number(unit.lessons && unit.lessons[0] && unit.lessons[0].src || unit.no) || 0; }
  function name(unit) { return msg("lessonFlow.lessonPrefix", number(unit)); }
  /* "3-dars · 经理对我印象不错" */
  function hanzi(unit) {
    var title = root.tr(unit.title) || "", cut = title.indexOf(" · ");
    return cut < 0 ? "" : title.slice(cut + 3);
  }
  function here() {
    var i = units().findIndex(function (u) { return (u.lessons || []).some(function (l) { return l.status === "current"; }); });
    if (i < 0) i = units().findIndex(function (u) { return (u.lessons || []).some(function (l) { return l.status !== "done"; }); });
    return i < 0 ? units().length - 1 : i;
  }

  /* ---------- the road ---------- */
  function smooth(p) {
    var out = [];
    for (var i = 0; i < p.length - 1; i++) {
      var a = p[Math.max(i - 1, 0)], b = p[i], c = p[i + 1], d = p[Math.min(i + 2, p.length - 1)];
      for (var s = 0; s < 24; s++) {
        var t = s / 24, u = 1 - t, q = [0, 1].map(function (k) {
          return u * u * u * b[k] + 3 * u * u * t * (b[k] + (c[k] - a[k]) / 6) + 3 * u * t * t * (c[k] - (d[k] - b[k]) / 6) + t * t * t * c[k];
        });
        out.push(q);
      }
    }
    return out.concat([p[p.length - 1]]);
  }
  /* n places on the road, equally far from each other. */
  function places(scene, n) {
    var road = ROADS[scene];
    if (n === road.length) return road;
    var line = smooth(road), far = [0], out = [];
    for (var i = 1; i < line.length; i++) far.push(far[i - 1] + Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]));
    var total = far[far.length - 1], from = n < 4 ? total * .1 : 0, step = n > 1 ? (total - from) / (n - 1) : 0;
    for (var k = 0, j = 0; k < n; k++) {
      while (j < far.length - 1 && far[j] < from + step * k) j++;
      out.push(line[j]);
    }
    return out;
  }

  /* ---------- one lesson ---------- */
  function wordsOf(lesson) {
    if (lesson.checkpoint) return [{ zh: String(lesson.zh || ""), py: String(lesson.py || "") }];
    var py = String(lesson.py || "").split(" · ");
    return String(lesson.zh || "").split(" · ").map(function (zh, i) { return { zh: zh, py: py[i] || "" }; });
  }
  function dress(path, unit) {
    if (path.dataset.scene) return;
    var scene = SCENES[(Math.max(1, number(unit)) - 1) % SCENES.length], wraps = all(".nodewrap", path), spots = places(scene, wraps.length), lessons = root.allLessons();
    path.dataset.scene = scene;
    path.insertAdjacentHTML("afterbegin", '<div class="cl-art" aria-hidden="true"><div class="cl-ink"></div><div class="cl-paint"></div></div>');
    wraps.forEach(function (wrap, k) {
      var node = $(".node", wrap), order = Number(node.dataset.lessonOrder), idx = order ? lessons.findIndex(function (l) { return Number(l.n) === order; }) : -1, lesson = lessons[idx];
      wrap.style.transform = "";
      wrap.style.left = spots[k][0] / W * 100 + "%";
      wrap.style.top = spots[k][1] / H * 100 + "%";
      if (!lesson) {
        /* The test after five lessons has no page of its own: it is a place, not a button. */
        if (node.classList.contains("boss")) { node.disabled = true; node.title = root.tr(unit.milestone && unit.milestone.title); node.setAttribute("aria-label", node.title); }
        return;
      }
      var word = lesson.checkpoint ? "复习" : wordsOf(lesson)[0].zh.replace(/[^\u3400-\u9fff]/g, ""), length = word.length;
      node.dataset.idx = idx;
      node.dataset.len = Math.min(5, length);
      node.disabled = false;
      node.removeAttribute("aria-disabled");
      node.setAttribute("aria-label", root.nodeSub(lesson) + ". " + wordsOf(lesson).map(function (w) { return w.zh; }).join(", "));
      all(".han", node).forEach(function (el) { el.remove(); });
      node.insertAdjacentHTML("beforeend", '<span class="cl-zh" lang="zh">' + esc(length === 4 ? word.slice(0, 2) + "\n" + word.slice(2) : word.slice(0, 6)) + "</span>");
    });
  }
  function reveal(path, unit) {
    var nodes = all(".node[data-idx]", path), now = nodes.find(function (n) { return n.classList.contains("current"); }), done = nodes.filter(function (n) { return n.classList.contains("done"); });
    if (now) return parseFloat(now.parentNode.style.left) + .5;
    if (!done.length) return -8;
    return done.length === nodes.length ? 108 : parseFloat(done[done.length - 1].parentNode.style.left) + 3;
  }
  function show(ui) {
    var left = course(), unit = units()[ui];
    if (!left || !unit) return;
    at.unit = ui;
    all(".path", left).forEach(function (path, i) { path.hidden = i !== ui; });
    all(".cl-card", left).forEach(function (card) { card.remove(); });
    var path = all(".path", left)[ui], zh = hanzi(unit), last = (unit.lessons || []).filter(function (l) { return l.checkpoint; })[0];
    dress(path, unit);
    $(".cl-title", left).innerHTML = (zh ? '<span class="cl-zi" lang="zh" style="--n:' + zh.length + '">' + esc(zh).replace(/[，。、]/g, "<i>$&</i>") + "</span>" : "")
      + '<span class="cl-of"><b>' + esc(number(unit) ? name(unit) : root.tr(unit.title)) + "</b>" + (last && last.py ? "<span>" + esc(last.py) + "</span>" : "") + "</span>";
    [["prev", ui - 1], ["next", ui + 1]].forEach(function (side) {
      var button = $(".cl-" + side[0], left), to = units()[side[1]];
      button.disabled = !to;
      button.dataset.go = side[1];
      button.setAttribute("aria-label", name(to || unit));
      button.title = to ? name(to) : "";
    });
    /* The colour grows to the current part when a part has just been passed. */
    var id = root.MAP.level + unit.no, to = reveal(path, unit), paint = $(".cl-paint", path), from = painted[id];
    path.style.setProperty("--to", to + "%");
    paint.style.setProperty("--at", (from === undefined ? to : from) + "%");
    if (from !== undefined && from !== to) root.requestAnimationFrame(function () { root.requestAnimationFrame(function () { paint.style.setProperty("--at", to + "%"); }); });
    painted[id] = to;
    var nodes = all(".node[data-idx]", path), pick = nodes.find(function (n) { return Number(n.dataset.idx) === at.pick; })
      || nodes.find(function (n) { return n.classList.contains("current"); }) || nodes[0];
    if (pick) choose(pick);
    else place();
  }

  /* ---------- the card of the chosen part ---------- */
  function actionOf(lesson, idx) {
    if (root.isPremiumLocked(lesson)) return { kind: "pro", icon: "crown", text: msg("proOffer.buy"), run: function () { root.openLockedLessonSheet(idx); } };
    if (lesson.status === "current") return { kind: "go", icon: "player-play", text: msg("cont"), run: function () { root.startLesson(idx); } };
    if (lesson.status === "done") return { kind: "again", icon: "refresh", text: msg("repeat"), run: function () { root.startLesson(idx); } };
    if (root.canOfferSkipTest(lesson)) return root.skipQuotaBlocked()
      ? { kind: "pro", icon: "crown", text: msg("proOffer.buy"), run: function () { root.openLockedLessonSheet(idx); } }
      : { kind: "test", icon: "bolt", text: root.skipI18n().offerTag, run: function () { root.offerSkipTest(idx); } };
    return { kind: "wait", icon: "lock", text: msg("finishPrev") };
  }
  function choose(node) {
    var path = node.closest(".path"), idx = Number(node.dataset.idx), lesson = root.allLessons()[idx], old = $(".cl-card", path);
    if (!lesson) return;
    at.pick = idx;
    all(".node[aria-pressed]", path).forEach(function (n) { n.setAttribute("aria-pressed", "false"); });
    node.setAttribute("aria-pressed", "true");
    if (old) old.remove();
    var act = actionOf(lesson, idx), words = wordsOf(lesson), stars = lesson.status === "done" ? Math.min(3, Number(lesson.stars) || 0) : 0;
    var part = lesson.part && lesson.src ? msg("lessonFlow.partPrefix", lesson.part) : root.nodeSub(lesson);
    var card = doc.createElement("div");
    card.className = "cl-card";
    card.innerHTML = '<div class="cl-head"><b>' + esc(part) + "</b>" + (stars ? '<span class="cl-stars" role="img" aria-label="' + stars + ' / 3">' + "★★★".slice(0, stars) + "<i>" + "★★★".slice(stars) + "</i></span>" : "") + "</div>"
      + '<div class="cl-words' + (lesson.checkpoint ? " one" : "") + '">' + words.slice(0, 5).map(function (w) { return '<span><b lang="zh">' + esc(w.zh) + "</b><small>" + esc(w.py) + "</small></span>"; }).join("") + "</div>"
      + root.loopNextSheetHtml(lesson)
      + (act.run ? '<button type="button" class="cl-cta" data-kind="' + act.kind + '">' + icon(act.icon) + "<span>" + esc(act.text) + "</span></button>" : '<div class="cl-cta" data-kind="wait">' + icon(act.icon) + "<span>" + esc(act.text) + "</span></div>")
      + '<i class="cl-stem" aria-hidden="true"></i>';
    /* Right after its part, so the keyboard reaches the button next. */
    node.closest(".prow").insertAdjacentElement("afterend", card);
    var button = $("button.cl-cta", card);
    if (button) {
      button.addEventListener("click", act.run);
      /* As the phone's sheet does: the first words are on their way before the lesson opens. */
      if (act.kind === "go") button.addEventListener("pointerenter", function () { root.warmLessonPreviewAudio(root.MAP.level, lesson.n); }, { once: true });
    }
    place();
  }
  /* The card stands over its part, clear of the other parts, the title and the
     bar: moved along or lifted on its stem, and beside the part when the sky is
     too low. All in pixels from the left and the bottom of the picture. */
  function place() {
    var left = course(), path = left && $(".path:not([hidden])", left);
    if (!path || !path.clientWidth) return;
    var w = path.clientWidth, h = w * H / W, room = left.clientHeight, wraps = all(".nodewrap", path);
    var xy = wraps.map(function (el) { return [parseFloat(el.style.left) / 100 * w, h - parseFloat(el.style.top) / 100 * h]; });
    var gap = xy.reduce(function (least, p, i) { return i ? Math.min(least, Math.hypot(p[0] - xy[i - 1][0], p[1] - xy[i - 1][1])) : least; }, 999);
    var d = Math.max(44, Math.min(74, Math.round(gap * .56)));
    path.style.setProperty("--d", d + "px");
    var card = $(".cl-card", path), node = $('.node[aria-pressed="true"]', path);
    if (!card || !node) return;
    var size = function (i) { return ($(".node", wraps[i]).classList.contains("current") ? d * 1.3 : d) / 2; };
    var me = wraps.indexOf(node.parentNode), x = xy[me][0], y = xy[me][1], r = size(me), cw = card.offsetWidth, ch = card.offsetHeight;
    var stage = left.getBoundingClientRect(), taken = xy.map(function (p, i) { var s = size(i) + 8; return i === me ? null : [p[0] - s, p[1] - s, p[0] + s, p[1] + s]; });
    all(".cl-zi,.cl-of,.ctop,.stk-dock", left).forEach(function (el) {
      var b = el.getBoundingClientRect();
      if (b.width && b.height) taken.push([b.left - stage.left - 3, stage.bottom - b.bottom - 3, b.right - stage.left + 3, stage.bottom - b.top + 3]);
    });
    var low = 12, high = w - cw - 18, best = null;
    function look(over, foot, side, cost) {
      if (best && cost >= best.cost) return true;
      if (over < low || over > high || foot < 12 || foot + ch > room - 12) return false;
      if (taken.some(function (t) { return t && over < t[2] && over + cw > t[0] && foot < t[3] && foot + ch > t[1]; })) return false;
      best = { over: over, foot: foot, side: side, cost: cost };
      return true;
    }
    var home = Math.max(low, Math.min(high, x - cw / 2)), foot = y + r + 24, lift, move;
    for (move = 0; move <= cw / 2; move += 2) [home - move, home + move].forEach(function (over) {
      if (over > x - 26 || over + cw < x + 26) return;
      for (lift = 0; lift < room; lift += 8) if (look(over, foot + lift, "", move + lift)) return;
    });
    if (!best) for (move = 0; move < ch / 2 - 30; move += 6) [y - ch / 2 + move, y - ch / 2 - move].forEach(function (at) {
      look(x - r - 26 - cw, at, "side", move);
      look(x + r + 26, at, "side right", move);
    });
    if (!best) best = { over: Math.min(home, x - 26), foot: Math.min(foot, room - ch - 12), side: "" };
    card.className = "cl-card" + (best.side ? " " + best.side : "");
    card.style.left = Math.round(best.over) + "px";
    card.style.bottom = Math.round(best.foot) + "px";
    card.style.setProperty("--x", Math.round(x - best.over) + "px");
    card.style.setProperty("--y", Math.round(y - best.foot) + "px");
    card.style.setProperty("--stem", Math.max(0, Math.round(best.foot - y - r - 14)) + "px");
  }

  /* ---------- the screen ---------- */
  function list() {
    root.App.openSheet('<div class="cl-all"><h2>' + esc(msg("proOffer.lessons")) + "</h2><div>" + (basics ? '<button type="button" class="done" onclick="App.closeSheet();startFoundationFromMap(true)"><b lang="zh">零</b><span>' + esc(basics) + "</span><small>" + icon("check") + "</small></button>" : "") + units().map(function (unit, i) {
      var lessons = unit.lessons || [], done = lessons.filter(function (l) { return l.status === "done"; }).length, now = i === here();
      return '<button type="button" class="' + (done === lessons.length ? "done" : now ? "now" : done ? "" : "far") + '" onclick="HskCourseLandscape.go(' + i + ')"' + (i === at.unit ? ' aria-current="true"' : "") + "><b>" + (number(unit) || i + 1)
        + '</b><span lang="zh">' + esc(hanzi(unit) || root.tr(unit.title)) + "</span><small>" + (done === lessons.length ? icon("check") : done || now ? done + "/" + lessons.length : icon("lock")) + "</small></button>";
    }).join("") + "</div></div>");
  }
  function go(ui) {
    root.App.closeSheet();
    at.pick = -1;
    show(ui);
  }
  function paint() {
    var left = $("#s-course>.cleft"), rail = $("#s-course>.crail");
    if (!wide.matches || !left || left.classList.contains("cl") || !units().length || all(".path", left).length !== units().length) return;
    if (!root.CSS || !root.CSS.supports("selector(:has(a))")) return; /* course-landscape.css stands on it */
    var current = root.allLessons().filter(function (l) { return l.status === "current"; })[0], key = root.MAP.level + ":" + (current ? current.n : "end");
    if (at.key !== key || !units()[at.unit]) at = { key: key, unit: here(), pick: -1 };
    left.classList.add("cl");
    var bar = $(".ctop", left), main = $(".cmain", left), start = $(".foundation-entry", main), plan = root.MAP.today;
    main.insertAdjacentHTML("afterbegin", '<h2 class="cl-title"></h2>');
    all(".qst-dock,.rcb-dock", main).forEach(function (dock) { bar.appendChild(dock); });
    /* Starter 0 waits in the strip; once passed, it is one of the lessons. */
    basics = start && root.foundationIsComplete() ? $("b", start).textContent.trim() : "";
    if (basics) start.remove();
    else if (start && rail) rail.insertBefore(start, rail.firstChild);
    bar.insertAdjacentHTML("beforeend", '<div class="cl-pager"><button type="button" class="cl-prev">' + icon("chevron-right") + '</button><button type="button" class="cl-list" aria-label="' + esc(msg("proOffer.lessons")) + '" title="' + esc(msg("proOffer.lessons")) + '">' + CELLS + '</button><button type="button" class="cl-next">' + icon("chevron-right") + "</button></div>");
    if (rail) {
      /* The road and its card already are the lesson of the plan. */
      all(".rl-task", rail).forEach(function (task, i) { if (plan && plan.tasks[i] && plan.tasks[i].type === "continue_lesson") task.classList.add("cl-lesson"); });
      rail.hidden = !$(".foundation-entry,.rl-card:not(:has(.cal))", rail);
    }
    $(".cl-list", bar).addEventListener("click", list);
    show(at.unit);
    if (eye) { eye.disconnect(); [left, $(".cl-title", left), bar].forEach(function (el) { eye.observe(el); }); }
  }
  /* A part is chosen first, and its card starts it; a second click does what the card says. */
  doc.addEventListener("click", function (event) {
    var left = course(), hit = left && event.target.closest && event.target.closest("#s-course .cl .node[data-idx],#s-course .cl-pager [data-go]");
    if (!hit) return;
    event.preventDefault();
    event.stopPropagation();
    if (hit.dataset.go) return go(Number(hit.dataset.go));
    if (hit.getAttribute("aria-pressed") !== "true") return choose(hit);
    var button = $("button.cl-cta", hit.closest(".path"));
    if (button) button.click();
  }, true);
  /* The first map can be there before the styles, and the strip can grow a line. */
  var eye = root.ResizeObserver ? new root.ResizeObserver(place) : null;
  if (!eye) root.addEventListener("resize", place);
  function redraw() { if ($("#s-course>.cleft")) root.renderCourse(); }
  if (wide.addEventListener) wide.addEventListener("change", redraw);

  root.HskCourseLandscape = { paint: paint, go: go, on: function () { return !!course(); } };
  paint();
})(typeof window !== "undefined" ? window : null);
