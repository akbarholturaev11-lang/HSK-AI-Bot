/* Quests: one module for the Telegram Mini App and the learner PWA.
 *
 * course-v3.html loads it only when the verified map has a `quests` block;
 * without that every screen stays as it was. The day's list is the plan card
 * of the map (`MAP.today`): this module only draws the chest that waits there
 * and opens it. The page behind the tile holds the month and the week. The
 * server decides every state and reward.
 */
(function (root) {
  "use strict";
  if (!root || root.HskQuests) return;
  var doc = root.document;
  var page = null, over = null, opening = false, ticker = 0, after = null;

  function msg(key, values) {
    var text = root.courseMessage("quests." + key, "");
    Object.keys(values || {}).forEach(function (name) { text = text.split("{" + name + "}").join(values[name]); });
    return text;
  }
  function esc(value) { return root.esc(value == null ? "" : value); }
  function $(selector) { return doc.querySelector(selector); }
  function quests() {
    var q = root.MAP && root.MAP.quests;
    if (q && !q.seenAt) q.seenAt = Date.now();
    return q || null;
  }
  function month(key) { return msg("months").split("|")[Number(String(key).slice(5, 7)) - 1] || ""; }
  function secondsOf(part) { return Number(part.seconds_left || 0) - (Date.now() - quests().seenAt) / 1000; }
  function left(part) {
    var seconds = secondsOf(part), n;
    if (seconds < 3600) return msg("minutes", { n: Math.max(1, Math.ceil(seconds / 60)) });
    if (seconds < 86400) return msg("hours", { n: Math.floor(seconds / 3600) });
    n = Math.floor(seconds / 86400);
    var forms = msg("days", { n: n }).split("|"); // Russian: "{n} день|дня|дней"
    var few = n % 10 > 1 && n % 10 < 5 && (n % 100 < 12 || n % 100 > 14);
    return forms.length < 3 || (n % 10 === 1 && n % 100 !== 11) ? forms[0] : n + " " + forms[few ? 1 : 2];
  }

  /* ---------- drawings: the canonical Panda (hsk-character-pack.js), the rest is ours ---------- */
  function inner(svg) { return svg.replace(/^<svg[^>]*>|<\/svg>$/g, ""); }
  function crop(svg, box) { return svg.replace(/viewBox="[^"]*"/, 'viewBox="' + box + '"'); }
  function panda(pose) { return root.HSKCharacters ? root.HSKCharacters.pandaWardrobe("course", pose, false) : ""; }
  function looking(x, y) {
    return panda("happy").replace(/class="hp-pupil"/g, 'class="hp-pupil" transform="translate(' + x + " " + y + ')"');
  }
  var INK = "#29241F";
  var BOX = '<rect x="12" y="52" width="136" height="72" rx="9" fill="#C23A32"/><path d="M12 78h136M12 101h136" stroke="#8E2620" stroke-width="4"/>'
    + '<path d="M12 61a9 9 0 0 1 9-9h15v72H21a9 9 0 0 1-9-9zM124 52h15a9 9 0 0 1 9 9v54a9 9 0 0 1-9 9h-15z" fill="#F4B92E"/><path d="M12 112v3a9 9 0 0 0 9 9h15v-12zM124 112v12h15a9 9 0 0 0 9-9v-3z" fill="#D9970F"/>'
    + '<circle cx="24" cy="72" r="4" fill="#B47A08"/><circle cx="24" cy="100" r="4" fill="#B47A08"/><circle cx="136" cy="72" r="4" fill="#B47A08"/><circle cx="136" cy="100" r="4" fill="#B47A08"/>';
  var CLOSED = BOX + '<g class="qs-lid"><path d="M12 54V40a32 32 0 0 1 32-32h72a32 32 0 0 1 32 32v14z" fill="#DB4C42"/><path d="M12 54V40A32 32 0 0 1 36 9v45zM124 54V9a32 32 0 0 1 24 31v14z" fill="#F4B92E"/><path d="M42 20h76" stroke="#fff" stroke-opacity=".35" stroke-width="5" stroke-linecap="round"/><path d="M8 48h144v9H8z" fill="#F4B92E"/><path d="M8 54h144v3H8z" fill="#D9970F"/></g>'
    + '<rect x="62" y="46" width="36" height="34" rx="13" fill="#F4B92E"/><rect x="68" y="52" width="24" height="22" rx="8" fill="#8E2620"/><circle cx="80" cy="60" r="4" fill="#FFE3A0"/><path d="M78 61h4l1.5 8h-7z" fill="#FFE3A0"/>';
  var CHEST = '<svg viewBox="0 0 160 132" aria-hidden="true">' + CLOSED + "</svg>";
  /* The same box with its lid standing behind it and the prize inside. */
  function openChestArt(prize) {
    return '<path d="M14 58V34a22 22 0 0 1 22-22h88a22 22 0 0 1 22 22v24z" fill="#F4B92E"/><path d="M24 58V37a15 15 0 0 1 15-15h82a15 15 0 0 1 15 15v21z" fill="#8E2620"/>' + prize + BOX
      + '<path d="M8 50h144v9H8z" fill="#F4B92E"/><path d="M8 56h144v3H8z" fill="#D9970F"/><rect x="64" y="53" width="32" height="22" rx="9" fill="#F4B92E"/><rect x="71" y="58" width="18" height="12" rx="5" fill="#8E2620"/>';
  }
  function coin(x, y, r) {
    return '<circle cx="' + x + '" cy="' + (y + 2) + '" r="' + r + '" fill="#C98A0C"/><circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="#FFCF4A"/><circle cx="' + x + '" cy="' + y + '" r="' + r * .76 + '" fill="none" stroke="#E09E14" stroke-width="2"/>'
      + '<text x="' + x + '" y="' + (y + r * .27) + '" text-anchor="middle" font-size="' + r * .72 + '" font-weight="800" fill="#7A5200">XP</text>';
  }
  function flake(x, y, r) {
    var arms = "";
    for (var i = 0; i < 6; i++) arms += '<path d="M0 0V' + -r * .62 + "M" + -r * .19 + " " + -r * .56 + "L0 " + -r * .37 + "L" + r * .19 + " " + -r * .56 + '" transform="rotate(' + i * 60 + ')"/>';
    return '<circle cx="' + x + '" cy="' + (y + 2) + '" r="' + r + '" fill="#2380B3"/><circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="#BFE6FA"/><g transform="translate(' + x + " " + y + ')" fill="none" stroke="#1D74A6" stroke-width="' + r * .13 + '" stroke-linecap="round" stroke-linejoin="round">' + arms + "</g>";
  }
  function paw(x, y, turn) { return '<ellipse cx="' + x + '" cy="' + y + '" rx="11" ry="8.5" fill="' + INK + '" transform="rotate(' + turn + " " + x + " " + y + ')"/>'; }
  function behind(art, arms) { return '<g transform="translate(36 8) scale(1.28)">' + (arms || "") + inner(art) + "</g>"; }
  /* The celebrating Panda without its own arms and sparks: here it holds or greets something. */
  function joy(arms) {
    return '<path d="M22 40l3 8 8 3-8 3-3 8-3-8-8-3 8-3zM182 26l2.4 6.6 6.6 2.4-6.6 2.4L182 44l-2.4-6.6-6.6-2.4 6.6-2.4z" fill="#fff" opacity=".9"/>'
      + behind(panda("celebrate").replace(/<g class="hp-left">.*?<\/g><g class="hp-right">.*?<\/g>/, "").replace(/<path class="hc-spark"[^>]*>/g, ""), arms);
  }
  var ARMS_UP = '<path d="M33 68Q17 60 16 41M67 68Q83 60 84 41" fill="none" stroke="' + INK + '" stroke-width="10" stroke-linecap="round"/><circle cx="16" cy="38" r="7" fill="' + INK + '"/><circle cx="84" cy="38" r="7" fill="' + INK + '"/>';
  function stage(content) { return '<svg viewBox="0 0 200 216" aria-hidden="true">' + content + "</svg>"; }
  function chestStage(kind) {
    var prize = kind === "both" ? coin(55, 35, 21) + flake(106, 35, 21) : kind === "freeze" ? flake(80, 31, 24) : coin(48, 40, 15) + coin(113, 40, 15) + coin(80, 32, 22);
    return stage('<ellipse cx="100" cy="208" rx="86" ry="8" opacity=".14"/>' + (kind
      ? joy(ARMS_UP) + '<g transform="translate(20 84)">' + openChestArt(prize) + "</g>"
      : behind(looking(0, 1.8)) + '<g class="qs-shake"><g transform="translate(20 84)">' + CLOSED + "</g>" + paw(58, 95, -8) + paw(142, 95, 8) + "</g>"));
  }
  /* The month badge: a plum-blossom medal with the month in Chinese, grey until it is earned. */
  function medal(key, earned) {
    var n = Number(String(key).slice(5, 7)), han = (n > 9 ? "十" : "") + (n === 10 ? "" : "一二三四五六七八九"[(n - 1) % 10]) + "月";
    var petals = "";
    for (var i = 0; i < 5; i++) {
      var turn = (i * 72 - 90) * Math.PI / 180;
      petals += '<circle cx="' + (60 + 30 * Math.cos(turn)).toFixed(1) + '" cy="' + (60 + 30 * Math.sin(turn)).toFixed(1) + '" r="27"/>';
    }
    return '<g class="qs-medal' + (earned ? " earned" : "") + '"><g class="a">' + petals + '</g><circle class="b" cx="60" cy="60" r="38" stroke-width="4"/><text class="c han" lang="zh" x="60" y="68" text-anchor="middle" font-size="' + (han.length > 2 ? 23 : 28) + '" font-weight="700">' + han + "</text></g>";
  }
  function badgeStage(key) {
    return stage(joy() + '<path d="M76 98Q46 106 49 142M124 98Q154 106 151 142" fill="none" stroke="' + INK + '" stroke-width="13" stroke-linecap="round"/><g transform="translate(43 95) scale(.95)">' + medal(key, true) + "</g>" + paw(50, 147, 70) + paw(150, 147, -70));
  }
  /* A learner without an avatar: a plain silhouette in their own colour. */
  var LEARNER = '<svg class="qs-me" viewBox="0 0 100 107"><path d="M50 8c17 0 28 11 28 29v5c4 0 7 3 7 8s-3 8-8 8c-3 13-13 21-27 21s-24-8-27-21c-5 0-8-3-8-8s3-8 7-8v-5C22 19 33 8 50 8z"/><path d="M40 74h20v13c14 1 23 11 27 29H13c4-18 13-28 27-29z"/></svg>';
  function snow(key) {
    if (["12", "01", "02"].indexOf(String(key).slice(5, 7)) < 0) return "";
    return '<svg class="qs-snow" viewBox="0 0 190 120" fill="currentColor" aria-hidden="true">' + [[58, 48, 2.6], [70, 22, 2], [52, 84, 2.2], [96, 12, 2.6], [132, 8, 1.8], [176, 26, 2.6], [182, 62, 2.2], [168, 92, 1.8], [30, 64, 1.6]].map(function (dot) {
      return '<circle cx="' + dot[0] + '" cy="' + dot[1] + '" r="' + dot[2] + '" opacity=".85"/>';
    }).join("") + "</svg>";
  }

  /* ---------- the tile and the chest of the plan card on Course ---------- */
  function paintCourse() {
    var dock = $("#s-course .qst-dock"), q = quests(), ready = !!q && q.week.chest === "ready";
    if (dock) dock.innerHTML = !q ? "" : '<button type="button" class="qst" onclick="HskQuests.open()" aria-label="'
      + esc(msg("title", { month: month(q.month.month) }) + (ready ? ". " + msg("open") : "")) + '"><span class="qst-in" aria-hidden="true">' + CHEST + "<b>" + esc(msg("tile")) + "</b></span>"
      + (ready ? '<span class="qst-n" aria-hidden="true">1</span>' : "") + "</button>";
    doc.querySelectorAll("#s-course .tgo-chest .qs-art").forEach(function (el) { el.innerHTML = CHEST; });
    var gift = $("#s-course .tnode.gift");
    if (gift) { gift.innerHTML = CHEST; gift.classList.add("drawn"); }
  }

  /* ---------- the page: the month and the week, never the day's tasks ---------- */
  function time(part) {
    return part.seconds_left > 0 ? '<span class="qs-time"><i class="ti ti-clock" aria-hidden="true"></i>' + esc(left(part)) + "</span>" : "";
  }
  /* The number is drawn twice so that it stays readable over the fill and over the empty part. */
  function bar(parts, goal) {
    var sum = Math.min(goal, parts.reduce(function (all, part) { return all + part[1]; }, 0)), text = sum + " / " + goal;
    return '<div class="qs-bar" role="progressbar" aria-valuemin="0" aria-valuemax="' + goal + '" aria-valuenow="' + sum + '">' + parts.map(function (part) {
      return '<i class="' + part[0] + '" style="width:' + Math.min(100, part[1] / goal * 100) + '%"></i>';
    }).join("") + "<span>" + text + '</span><span aria-hidden="true" style="clip-path:inset(0 ' + (100 - sum / goal * 100) + '% 0 0)">' + text + "</span></div>";
  }
  function share(kind, name, xp, note) {
    return '<div class="qs-share"><u class="' + kind + '" aria-hidden="true"></u><b>' + esc(name) + (note ? "<small>" + esc(note) + "</small>" : "") + "</b><em>" + xp + " XP</em></div>";
  }
  function body() {
    var q = quests(), m = q.month, w = q.week;
    return '<div class="qs-band">' + snow(m.month) + '<div class="qs-top"><button type="button" class="qs-back hsk-native-back-duplicate" onclick="HskQuests.close()" aria-label="'
      + esc(root.courseMessage("pwaProgress.back", "")) + '"><i class="ti ti-arrow-left" aria-hidden="true"></i></button><div><h1 id="qs-title" tabindex="-1">' + esc(msg("title", { month: month(m.month) })) + "</h1>" + time(m) + "</div></div>"
      + '<div class="qs-box"><div class="qs-peek" aria-hidden="true"><span>' + crop(looking(-1.3, 1.6), "10 3 80 68") + '</span><i></i><i></i></div><p class="qs-goal">' + esc(msg("monthGoal", { n: m.goal })) + '</p><div class="qs-line">'
      + bar([["mate", Math.min(m.opened, m.goal)]], m.goal) + '<svg class="qs-end round" viewBox="0 0 120 120" aria-hidden="true">' + medal(m.month, m.opened >= m.goal) + "</svg></div></div></div>"
      + '<div class="qs-week"><div class="qs-sec"><h2>' + esc(msg("week")) + "</h2>" + time(w) + '</div><div class="qs-scene" aria-hidden="true"><i>' + LEARNER + "</i><i>" + crop(panda("happy"), "8 0 84 90") + "</i></div>"
      + '<p class="qs-goal">' + esc(msg("weekGoal", { n: w.goal })) + '</p><div class="qs-line">' + bar([["me", Math.min(w.me, w.goal)], ["mate", w.panda]], w.goal) + '<span class="qs-end ' + w.chest + '">' + CHEST + "</span></div>"
      + '<div class="qs-shares">' + share("me", root.courseMessage("you", ""), w.me) + share("mate", msg("panda"), w.panda, msg("pace", { n: w.pace })) + "</div>"
      + (w.chest === "ready" ? '<button type="button" class="qs-btn" onclick="HskQuests.openWeek()">' + esc(msg("open")) + "</button>" : w.chest === "opened" ? '<span class="qs-said">' + esc(msg("opened")) + "</span>" : "") + "</div>";
  }
  function refresh() {
    paintCourse();
    if (!page) return;
    if (!quests()) { close(); return; } // closed for this learner while the page was open
    var held = doc.activeElement && page.contains(doc.activeElement);
    page.innerHTML = body();
    if (held) page.querySelector("#qs-title").focus({ preventScroll: true });
  }
  /* When the learner's week or month ends, ask what is true now. */
  function tick() {
    var q = quests();
    if (!q) return;
    if (secondsOf(q.month) <= 0 || (q.week.seconds_left > 0 && secondsOf(q.week) <= 0)) root.refreshCourseProgress();
    else if (!over) refresh();
  }
  function behindLayer() {
    [$("#s-course"), $("#nav")].forEach(function (el) { if (el) el.inert = !!(page || over); });
    if (page) page.inert = !!over;
    doc.documentElement.classList.toggle("qs-open", !!(page || over));
    doc.removeEventListener("keydown", onKey);
    if (page || over) doc.addEventListener("keydown", onKey);
    root.NavBack.sync();
  }
  function onKey(event) {
    var top = root.NavBack.top();
    if (event.key !== "Escape" || !top || top.id !== "quests") return;
    event.preventDefault();
    root.NavBack.goBack();
  }
  function open() {
    if (page || !quests()) return;
    page = doc.createElement("section");
    page.id = "quests";
    page.setAttribute("aria-labelledby", "qs-title");
    doc.body.appendChild(page);
    behindLayer();
    ticker = root.setInterval(tick, 30000);
    refresh();
    tick();
    if (page) page.querySelector("#qs-title").focus({ preventScroll: true });
  }
  function close() {
    if (!page) return;
    page.remove();
    page = null;
    root.clearInterval(ticker);
    behindLayer();
    var tile = $("#s-course .qst");
    if (tile) tile.focus({ preventScroll: true });
  }

  /* ---------- opening ---------- */
  function show(look, texts, art) {
    if (!over) {
      over = doc.createElement("section");
      over.id = "qs-over";
      over.setAttribute("role", "dialog");
      over.setAttribute("aria-modal", "true");
      doc.body.appendChild(over);
      behindLayer();
    }
    over.className = look;
    over.innerHTML = '<div class="qs-txt">' + texts.map(function (text) { return "<b>" + esc(text) + "</b>"; }).join("") + '</div><div class="qs-art">' + art + '</div><div class="qs-foot">'
      + (texts.length ? '<button type="button" class="qs-btn" onclick="HskQuests.back()">' + esc(root.chestT().cont) + "</button>" : "") + "</div>";
    over.setAttribute("aria-label", texts.join(", ") || msg("open"));
    if (texts.length) over.querySelector(".qs-btn").focus({ preventScroll: true });
  }
  function leave() {
    if (!over) return;
    over.remove();
    over = null;
    behindLayer();
    root.renderCourse(); // the card, the chips and the tile follow the answer
    refresh();
  }
  /* Back and the button: first the reward, then the badge, then where the learner was. */
  function back() {
    if (over) {
      if (opening) return;
      var next = after;
      after = null;
      if (next) next(); else leave();
    } else close();
  }
  function adopt(answer) {
    var map = root.MAP;
    map.quests = answer.quests;
    ["xp", "daily_xp", "weekly_xp", "reward_chest", "streak_freezes"].forEach(function (key) {
      if (map.progress && answer[key] !== undefined) map.progress[key] = answer[key];
    });
    if (map.today && typeof answer.daily_xp === "number") map.today.done_xp = answer.daily_xp;
  }
  function reveal(answer) {
    var freeze = false, xp = false;
    var texts = answer.rewards.map(function (reward) {
      if (reward.type === "freeze") { freeze = true; return root.chestT().freeze; }
      xp = true;
      return "+" + Number(reward.value) + " XP";
    });
    after = answer.badge ? function () { show("red", [msg("badge", { month: month(answer.badge) })], badgeStage(answer.badge)); } : null;
    show(freeze && !xp ? "ice" : "", texts, chestStage(freeze ? xp ? "both" : "freeze" : "xp"));
    root.beep([659, 784, 1046, 1318]);
    root.haptic("heavy");
  }
  /* The closed chest shakes while the server answers, then opens by itself. */
  function take(chest, day) {
    if (opening) return;
    var map = root.MAP, scope = root.localUserScope(), started = Date.now();
    var controller = typeof AbortController === "function" ? new AbortController() : null;
    opening = true;
    show("", [], chestStage(""));
    root.boundedSectionRequest(root._apiPost("/api/v3/quests/chest", { chest: chest, day: day }, controller ? { signal: controller.signal } : {})
      .then(function (response) {
        return response.json().then(function (answer) {
          if (response.ok && answer && answer.ok) return answer;
          var error = new Error("quests");
          error.status = response.status;
          throw error;
        }, function (error) { error.status = response.status; throw error; });
      }), controller).then(function (answer) {
      return new Promise(function (resolve) {
        root.setTimeout(function () { resolve(answer); }, root.fxOff() ? 0 : Math.max(0, 900 - (Date.now() - started)));
      });
    }).then(function (answer) {
      opening = false;
      if (root.localUserScope() !== scope || !root.MAP) { leave(); return; }
      if (root.MAP === map) adopt(answer); else root.refreshCourseProgress(true); // another level was loaded meanwhile
      reveal(answer);
    }).catch(function (error) {
      opening = false;
      leave();
      // The day or the plan changed meanwhile: show what is true now.
      if (error.status === 404 || error.status === 409) { root.refreshCourseProgress(true); return; }
      root.toast(root.serverSaveErrorText(), 2200);
      if (root.HskDiag) root.HskDiag.report("learning_rewards", "save_unconfirmed", "course_v3", error.status >= 400 ? error.status : error);
    });
  }
  function openChest() { var q = quests(); if (q && q.chest) take(q.chest.chest, q.chest.day); }
  function openWeek() { var q = quests(); if (q && q.week.chest === "ready") take("week", q.week.start); }

  root.HskQuests = { open: open, close: close, back: back, openChest: openChest, openWeek: openWeek, refresh: refresh, backTarget: function () { return over || page; } };
})(window);
