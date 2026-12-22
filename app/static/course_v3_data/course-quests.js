/* Quests: one module for the Telegram Mini App and the learner PWA.
 *
 * course-v3.html loads it only when the verified map has a `quests` block;
 * without that every screen stays as it was. Quests has no tasks of its own:
 * it draws `MAP.today`, the plan the Course map already shows, and adds a
 * chest to each task and to the XP goal. The server decides every state.
 */
(function (root) {
  "use strict";
  if (!root || root.HskQuests) return;
  var doc = root.document;
  var page = null, opening = false, ticker = 0;

  function msg(key, values) {
    var text = root.courseMessage("quests." + key, "");
    Object.keys(values || {}).forEach(function (name) { text = text.split("{" + name + "}").join(values[name]); });
    return text;
  }
  function esc(value) { return root.esc(value == null ? "" : value); }
  function $(selector) { return doc.querySelector(selector); }
  /* The live block. Its end is fixed on this device's clock when it is first seen. */
  function quests() {
    var q = root.MAP && root.MAP.quests;
    if (q && !q.endsAt) q.endsAt = Date.now() + Number(q.seconds_left || 0) * 1000;
    return q || null;
  }

  /* ---------- drawings (our own) ---------- */
  function chestArt(body, lid, dark) {
    return '<svg viewBox="0 0 160 132" aria-hidden="true"><rect x="12" y="52" width="136" height="72" rx="9" fill="' + body + '"/><path d="M12 78h136M12 101h136" stroke="' + dark + '" stroke-width="4"/>'
      + '<path d="M12 61a9 9 0 0 1 9-9h15v72H21a9 9 0 0 1-9-9zM124 52h15a9 9 0 0 1 9 9v54a9 9 0 0 1-9 9h-15z" fill="#F4B92E"/><path d="M12 112v3a9 9 0 0 0 9 9h15v-12zM124 112v12h15a9 9 0 0 0 9-9v-3z" fill="#D9970F"/>'
      + '<circle cx="24" cy="72" r="4" fill="#B47A08"/><circle cx="24" cy="100" r="4" fill="#B47A08"/><circle cx="136" cy="72" r="4" fill="#B47A08"/><circle cx="136" cy="100" r="4" fill="#B47A08"/>'
      + '<g class="qs-lid"><path d="M12 54V40a32 32 0 0 1 32-32h72a32 32 0 0 1 32 32v14z" fill="' + lid + '"/><path d="M12 54V40A32 32 0 0 1 36 9v45zM124 54V9a32 32 0 0 1 24 31v14z" fill="#F4B92E"/><path d="M42 20h76" stroke="#fff" stroke-opacity=".35" stroke-width="5" stroke-linecap="round"/><path d="M8 48h144v9H8z" fill="#F4B92E"/><path d="M8 54h144v3H8z" fill="#D9970F"/></g>'
      + '<rect x="62" y="46" width="36" height="34" rx="13" fill="#F4B92E"/><rect x="68" y="52" width="24" height="22" rx="8" fill="' + dark + '"/><circle cx="80" cy="60" r="4" fill="#FFE3A0"/><path d="M78 61h4l1.5 8h-7z" fill="#FFE3A0"/></svg>';
  }
  var RED = chestArt("#C23A32", "#DB4C42", "#8E2620");
  var DAY = [chestArt("#2A8F62", "#38AD79", "#1B6646"), chestArt("#2C7FB8", "#3E9AD6", "#1D5A85"), chestArt("#8A5A2B", "#A66B33", "#5C3A18")];
  function lamp(x, scale, drop) {
    return '<g transform="translate(' + x + ' 0) scale(' + scale + ')"><path d="M30 0v' + drop + '" stroke="#F4B92E" stroke-width="2.5"/><g transform="translate(0 ' + drop + ')"><path d="M20 0h20v6H20zM20 40h20v6H20z" fill="#D9970F"/><rect x="4" y="5" width="52" height="36" rx="18" fill="#F7C64A"/><path d="M30 5c-15 8-15 28 0 36M30 5c15 8 15 28 0 36M30 5v36" stroke="#D9970F" stroke-width="2.5" fill="none"/><path d="M26 46v14M30 46v18M34 46v14" stroke="#F4B92E" stroke-width="2.5" stroke-linecap="round"/></g></g>';
  }
  var LAMPS = '<svg class="qs-lamps" viewBox="0 0 132 118" aria-hidden="true">' + lamp(0, .86, 2) + lamp(64, 1.08, 14) + "</svg>";

  /* ---------- the tile on the Course map ---------- */
  function paintTile() {
    var dock = $("#s-course .qst-dock"), q = quests();
    if (!dock) return;
    dock.innerHTML = !q ? "" : '<button type="button" class="qst" onclick="HskQuests.open()" aria-label="'
      + esc(msg("title") + (q.ready ? ", " + msg("open") + ": " + q.ready : "")) + '"><span class="qst-in" aria-hidden="true">' + RED + "<b>" + esc(msg("tile")) + "</b></span>"
      + (q.ready ? '<span class="qst-n" aria-hidden="true">' + Number(q.ready) + "</span>" : "") + "</button>";
  }

  /* ---------- the page ---------- */
  function left(q) {
    var minutes = Math.max(1, Math.ceil((q.endsAt - Date.now()) / 60000));
    return minutes < 60 ? msg("minutes", { n: minutes }) : msg("hours", { n: Math.floor(minutes / 60) });
  }
  /* The number is drawn twice so that it stays readable over the fill and over the empty part. */
  function bar(done, goal) {
    var shown = Math.min(done, goal), width = goal > 0 ? shown / goal * 100 : 0, text = shown + " / " + goal;
    return '<span class="qs-bar"><i style="width:' + width + '%"></i><span>' + text + '</span><span aria-hidden="true" style="clip-path:inset(0 '
      + (100 - width) + '% 0 0)">' + text + "</span></span>";
  }
  function row(index, key, name, icon, done, goal, action) {
    var state = quests().chests[key] || "locked", ready = state === "ready";
    var inner = '<span class="qs-name"><i class="ti ti-' + icon + '" aria-hidden="true"></i>' + esc(name) + '</span><span class="qs-line">' + bar(done, goal)
      + '<span class="qs-chest" aria-hidden="true">' + DAY[index % 3] + "</span></span>"
      + (state === "locked" ? "" : '<span class="qs-said">' + esc(msg(ready ? "open" : "opened")) + "</span>");
    var click = ready ? "HskQuests.openChest('" + key + "')" : action ? "HskQuests.close();" + action : "";
    return click ? '<button type="button" class="qs-row ' + state + '" data-chest="' + key + '" onclick="' + click + '"' + (ready && opening ? " disabled" : "") + ">" + inner + "</button>"
      : '<div class="qs-row ' + state + '" data-chest="' + key + '">' + inner + "</div>";
  }
  function daily() {
    var q = quests(), plan = root.MAP && root.MAP.today;
    if (root.MAP && root.MAP.todayRefreshFailed) return '<div class="qs-retry">' + root.todayPlanRetryHtml() + "</div>";
    if (!q || !plan || !plan.tasks) return "";
    return '<div class="qs-sec"><h2>' + esc(msg("day")) + '</h2><span class="qs-time"><i class="ti ti-clock" aria-hidden="true"></i>' + esc(left(q)) + "</span></div>"
      + row(0, "goal", msg("goal", { n: plan.goal_xp }), plan.done_xp >= plan.goal_xp ? "check" : "target-arrow", plan.done_xp, plan.goal_xp, "")
      + plan.tasks.map(function (task, at) {
        return row(at + 1, task.type, root.todayTaskLabel(task), root.todayTaskIcon(task), task.done ? 1 : 0, 1,
          task.done || !task.available ? "" : root.todayTaskAction(task) || "");
      }).join("");
  }
  function refresh() {
    paintTile();
    if (!page) return;
    if (!quests()) { close(); return; } // closed for this learner while the page was open
    var held = doc.activeElement && doc.activeElement.getAttribute && page.contains(doc.activeElement)
      && doc.activeElement.getAttribute("data-chest");
    page.querySelector(".qs-body").innerHTML = daily();
    if (held) (page.querySelector('button[data-chest="' + held + '"]') || page.querySelector(".qs-back")).focus({ preventScroll: true });
  }
  /* After the learner's midnight the plan is a new one, so ask for it. */
  function tick() {
    var q = quests();
    if (q && q.endsAt <= Date.now()) root.refreshCourseProgress();
    else refresh();
  }
  function behind(inert) {
    [$("#s-course"), $("#nav")].forEach(function (el) { if (el) el.inert = inert; });
  }
  function onKey(event) {
    if (event.key !== "Escape" || root.NavBack.top() === null || root.NavBack.top().id !== "quests") return;
    event.preventDefault();
    root.NavBack.goBack();
  }
  function open() {
    if (page || !quests()) return;
    page = doc.createElement("section");
    page.id = "quests";
    page.className = "on";
    page.setAttribute("aria-labelledby", "qs-title");
    page.innerHTML = '<div class="qs-band">' + LAMPS + '<button type="button" class="qs-back hsk-native-back-duplicate" onclick="HskQuests.close()" aria-label="'
      + esc(root.courseMessage("pwaProgress.back", "")) + '"><i class="ti ti-arrow-left" aria-hidden="true"></i></button><h1 id="qs-title" tabindex="-1">' + esc(msg("title")) + '</h1></div><div class="qs-body"></div>';
    doc.body.appendChild(page);
    doc.documentElement.classList.add("qs-open");
    behind(true);
    doc.addEventListener("keydown", onKey);
    ticker = root.setInterval(tick, 30000);
    tick();
    page.querySelector("#qs-title").focus({ preventScroll: true });
    root.NavBack.sync();
  }
  function close() {
    if (!page) return;
    page.remove();
    page = null;
    root.clearInterval(ticker);
    doc.removeEventListener("keydown", onKey);
    doc.documentElement.classList.remove("qs-open");
    behind(false);
    var tile = $("#s-course .qst");
    if (tile) tile.focus({ preventScroll: true });
    root.NavBack.sync();
  }

  /* ---------- a chest ---------- */
  function adopt(answer) {
    var map = root.MAP;
    map.quests = answer.quests;
    ["xp", "daily_xp", "weekly_xp", "reward_chest", "streak_freezes"].forEach(function (key) {
      if (map.progress && answer[key] !== undefined) map.progress[key] = answer[key];
    });
    if (map.today && typeof answer.daily_xp === "number") map.today.done_xp = answer.daily_xp;
  }
  function openChest(chest) {
    if (opening) return;
    var map = root.MAP, scope = root.localUserScope();
    var controller = typeof AbortController === "function" ? new AbortController() : null;
    opening = true;
    refresh();
    root.boundedSectionRequest(root._apiPost("/api/v3/quests/chest", { chest: chest }, controller ? { signal: controller.signal } : {})
      .then(function (response) {
        return response.json().then(function (answer) {
          if (response.ok && answer && answer.ok) return answer;
          var error = new Error("quests");
          error.status = response.status;
          throw error;
        }, function (error) { error.status = response.status; throw error; });
      }), controller).then(function (answer) {
      opening = false;
      if (root.localUserScope() !== scope || !root.MAP) return;
      if (root.MAP !== map) { root.refreshCourseProgress(true); return; } // another level was loaded meanwhile
      adopt(answer);
      refresh();
      var xp = answer.reward.type === "xp" ? answer.reward.value : 0;
      root.App.renderChestOverlay(xp, { ok: true, duplicate: answer.duplicate, reward_type: answer.reward.type, awarded_xp: answer.awarded_xp });
    }, function (error) {
      opening = false;
      refresh();
      // The day or the plan changed meanwhile: show what is true now.
      if (error.status === 404 || error.status === 409) { root.refreshCourseProgress(true); return; }
      root.toast(root.serverSaveErrorText(), 2200);
      if (root.HskDiag) root.HskDiag.report("learning_rewards", "save_unconfirmed", "course_v3", error.status >= 400 ? error.status : error);
    });
  }

  root.HskQuests = { open: open, close: close, openChest: openChest, refresh: refresh, backTarget: function () { return page; } };
})(window);
