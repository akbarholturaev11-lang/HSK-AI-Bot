/* Course friends: one module for the Telegram Mini App and the learner PWA.
 *
 * course-v3.html loads it only when the verified map says this learner has
 * Friends; without that every screen stays as it was. The server decides who
 * is what (`state`); this file draws the answer and sends one of four commands.
 * A person is named only by the opaque reference the server gave.
 */
(function (root) {
  "use strict";
  if (!root || root.HskFriends) return;
  var doc = root.document;
  var FRESH_MS = 60000;
  var data = null, failed = false, loadedAt = 0, owner = "", pending = null, sending = false;
  var invitedPending = null, person = null, found = null, confirmed = null, ageFor = null, ageAsked = false;
  var justNow = ""; // whose card changed a moment ago: it lands once

  function msg(key, values) {
    var text = root.courseMessage("friends." + key, "");
    Object.keys(values || {}).forEach(function (name) { text = text.split("{" + name + "}").join(values[name]); });
    return text;
  }
  function esc(value) { return root.esc(value == null ? "" : value); }
  // Tabler 3.30.0 (MIT) icons that the pages' icon font (hsk-pwa-icons.css) does not hold.
  // An icon of that font is named in full, `ti-<name>`, so its build check finds it here.
  var DRAWN = {
    "qrcode": "M4 4m0 1a1 1 0 0 1 1 -1h4a1 1 0 0 1 1 1v4a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1zM7 17l0 .01M14 4m0 1a1 1 0 0 1 1 -1h4a1 1 0 0 1 1 1v4a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1zM7 7l0 .01M4 14m0 1a1 1 0 0 1 1 -1h4a1 1 0 0 1 1 1v4a1 1 0 0 1 -1 1h-4a1 1 0 0 1 -1 -1zM17 7l0 .01M14 14l3 0M20 14l0 .01M14 14l0 3M14 20l3 0M17 17l3 0M20 17l0 3",
    "user-check": "M8 7a4 4 0 1 0 8 0a4 4 0 0 0 -8 0M6 21v-2a4 4 0 0 1 4 -4h4M15 19l2 2l4 -4",
    "user-x": "M8 7a4 4 0 1 0 8 0a4 4 0 0 0 -8 0M6 21v-2a4 4 0 0 1 4 -4h3.5M22 22l-5 -5M17 22l5 -5",
    "ban": "M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0 -18 0M5.7 5.7l12.6 12.6"
  };
  function icon(name) {
    return DRAWN[name] ? '<svg class="ti" viewBox="0 0 24 24" aria-hidden="true"><path d="' + DRAWN[name] + '"/></svg>'
      : '<i class="ti ' + name + '" aria-hidden="true"></i>';
  }
  function $(selector) { return doc.querySelector(selector); }
  function screenOpen() { return root.SCREEN === "rating" && root.ratingTabCur === "friends"; }
  function layerOpen(id) { var el = doc.getElementById(id); return !!(el && el.classList.contains("on")); }

  /* ---------- data ---------- */
  function post(command, body) {
    var controller = typeof AbortController === "function" ? new AbortController() : null;
    var request = root._apiPost("/api/v3/friends/" + command, body || {}, controller ? { signal: controller.signal } : {})
      .then(function (response) {
        return response.json().then(function (answer) {
          if (response.ok && answer && answer.ok) return answer;
          var error = new Error("friends");
          error.status = response.status;
          error.code = String(answer && answer.error || "");
          throw error;
        }, function (error) { error.status = response.status; throw error; });
      });
    return root.boundedSectionRequest(request, controller);
  }
  function report(failure, error) {
    if (root.HskDiag) root.HskDiag.report("friends", failure, "friends", error && error.status >= 400 ? error.status : error);
  }
  function load(force) {
    var scope = root.localUserScope();
    if (owner !== scope) { owner = scope; data = null; failed = false; pending = null; ageAsked = false; }
    if (pending) return pending;
    if (data && !force && Date.now() - loadedAt < FRESH_MS) return Promise.resolve(data);
    var request = post("overview").then(function (answer) {
      if (pending !== request) return;
      data = answer; failed = false; loadedAt = Date.now();
    }, function (error) {
      if (pending !== request) return;
      failed = true; report("load_failed", error);
    }).then(function () {
      if (pending !== request) return data;
      pending = null;
      if (data && data.enabled === false) root.MAP.friends = false; // closed while this page was open
      paint();
      return data;
    });
    pending = request;
    return request;
  }
  /* The invited people of today's screen, for when there is no friend data. */
  function loadInvited() {
    if (root.referralMeta.loaded || invitedPending) return invitedPending || Promise.resolve();
    invitedPending = root.loadReferrals().catch(function () { root.referralUsers = []; }).then(function () {
      invitedPending = null; paint();
    });
    return invitedPending;
  }
  function people(state) {
    return (data && data.people || []).filter(function (p) { return p.state === state; });
  }
  function byRef(ref) {
    return (data && data.people || []).filter(function (p) { return p.person_ref === ref; })[0] || null;
  }
  /* Requests from the rating that show who asked once the age is known. */
  function waitingCount() { return data && data.age_needed ? Number(data.waiting || 0) : 0; }
  function keep(answer) {
    var before = byRef(answer.person_ref);
    if (before && before.invite) answer.invite = before.invite;
    data.people = data.people.filter(function (p) { return p !== before; });
    if (answer.state !== "none" || answer.invite) data.people.push(answer);
    data.people.sort(function (a, b) {
      return a.state === "friend" && b.state === "friend" ? b.weekly_xp - a.weekly_xp : 0;
    });
  }
  function act(action, who) {
    if (sending) return;
    sending = true;
    var body = { action: action };
    if (who.code) body.code = who.code; else body.person_ref = who.ref;
    post("action", body).then(function (answer) {
      if (!data) return load(true);
      keep(answer.person);
      if (action === "add") celebrate(answer.person);
      return null;
    }).catch(function (error) {
      // This page did not know yet that the age is needed.
      if (error.code === "friend_age_needed") { openAge(who.ref); return null; }
      var known = { friend_limit: "limitFriends", friend_request_limit: "limitRequests", friend_self: "codeOwn", friend_link_only: "linkOnly" }[error.code];
      root.toast(msg(known || "actionError"), 2400);
      if (!known) report("save_unconfirmed", error);
      if (/^friend/.test(error.code || "") && !known) return load(true); // the other side changed meanwhile
      return null;
    }).then(function () { sending = false; paint(); });
  }
  /* From the rating the age rule needs a birth year, asked once and only here;
     an invitation or an answer to a visible request does not. */
  function add(ref) {
    var p = byRef(ref);
    if (data && data.age_needed && !(p && (p.invite || p.state === "asks_you"))) openAge(ref);
    else act("add", { ref: ref });
  }
  function celebrate(p) {
    justNow = p.person_ref;
    setTimeout(function () { if (justNow === p.person_ref) justNow = ""; }, 700);
    if (p.state !== "friend") { root.momentCue("ask"); root.toast(msg("asked")); return; }
    // Two avatars step towards each other and meet with the sound.
    var me = root.PROF || {};
    root.momentCue("friends");
    root.toast(msg("nowFriends", { name: name(p) }), 3000);
    $("#toast").insertAdjacentHTML("afterbegin", '<span class="fr-met" aria-hidden="true">'
      + avatar({ name: me.avatar || "学", avatar_key: me.avatar_key }) + avatar(p) + "<i></i><i></i><i></i><i></i><i></i></span>");
  }

  /* ---------- parts ---------- */
  function name(p) { return p.name || "HSK Student"; }
  function avatar(p) {
    return '<span class="fr-av' + (p.avatar_key ? " art" : "") + '">'
      + (p.avatar_key ? root.pwaAvatarArt(p.avatar_key) : esc(Array.from(name(p))[0].toUpperCase())) + "</span>";
  }
  function button(cls, action, label, glyph, extra) {
    return '<button type="button" class="fr-btn ' + cls + '" data-fr="' + action + '"' + (extra || "") + ">" + (glyph ? icon(glyph) : "") + esc(label) + "</button>";
  }
  function iconButton(action, label, glyph, extra) {
    return '<button type="button" class="fr-ib" data-fr="' + action + '" aria-label="' + esc(label) + '"' + (extra || "") + ">" + icon(glyph) + "</button>";
  }
  function landed(p) { return p.person_ref && p.person_ref === justNow ? " fr-new" : ""; }
  function refAttr(p) { return ' data-ref="' + esc(p.person_ref) + '"'; }
  function section(title, rows, right) {
    return rows ? '<section><h2 class="fr-sec"><span>' + esc(title) + "</span>" + (right ? "<span>" + esc(right) + "</span>" : "") + "</h2>" + rows + "</section>" : "";
  }
  function inviteLabel(p) {
    var r = root.rl();
    return p.invite === "inviter" ? msg("invitedYou") : p.invite === "active" ? r.active : r.pending;
  }
  function row(p, small, tail) {
    return '<div class="fr-row' + landed(p) + '"><button type="button" class="fr-tap" data-fr="open"' + refAttr(p) + ">" + avatar(p)
      + '<span class="fr-nm">' + esc(name(p)) + (small ? "<small>" + small + "</small>" : "") + "</span></button>" + (tail || "") + "</div>";
  }
  function facts(p) {
    return (p.streak ? '<span class="fr-streak">' + icon("ti-flame") + Number(p.streak) + "</span>" : "")
      + (p.studied_today ? '<span class="fr-today">' + icon("ti-check") + esc(msg("studiedToday")) + "</span>" : "");
  }
  function friendRow(p) {
    var invited = p.invite && p.invite !== "inviter" ? "<span>" + esc(msg("inviteStatus", { status: inviteLabel(p) })) + "</span>" : "";
    return row(p, facts(p) + invited, '<span class="fr-xp">' + Number(p.weekly_xp || 0).toLocaleString("ru") + "</span>");
  }
  function invitedFallback() {
    if (!root.referralMeta.loaded) return "";
    var r = root.rl();
    return section(msg("byInvite"), root.referralUsers.map(function (u, index) {
      return '<div class="fr-row"><button type="button" class="fr-tap" data-fr="invited" data-index="' + index + '"><span class="fr-av">' + esc(u.a)
        + '</span><span class="fr-nm">' + esc(u.n) + "<small>" + esc(u.refStatus === "active" ? r.active : r.pending) + "</small></span></button></div>";
    }).join(""));
  }
  function skeletonRows() {
    return [132, 96, 150, 110].map(function (width) {
      return '<div class="fr-row"><span class="fr-av fr-sk"></span><span class="fr-nm"><span class="fr-sk" style="width:' + width + 'px;height:15px"></span>'
        + '<small><span class="fr-sk" style="width:74px;height:11px"></span></small></span><span class="fr-sk" style="width:34px;height:14px"></span></div>';
    }).join("");
  }

  /* ---------- the Friends screen ---------- */
  function body() {
    if (!data && !failed) {
      return '<div role="status" aria-busy="true" aria-label="' + esc(root.commonMessage("state.loading", "")) + '">'
        + section(root.rl().friends, skeletonRows(), msg("weekXp")) + "</div>";
    }
    if (!data) {
      return '<div class="fr-box" role="alert"><h2>' + esc(msg("loadError")) + "</h2>"
        + button("", "retry", root.ratingRetryText(), "ti-refresh") + "</div>" + invitedFallback();
    }
    if (!data.friends_on) {
      return '<div class="fr-box"><h2>' + esc(msg("offTitle")) + "</h2><p>" + esc(msg("offHint")) + "</p>"
        + button("", "on", msg("turnOn")) + "</div>" + invitedFallback();
    }
    var asks = people("asks_you"), friends = people("friend"), sent = people("asked"), waiting = waitingCount();
    var invited = people("none").filter(function (p) { return p.invite; });
    var empty = asks.length || friends.length || sent.length || waiting ? "" : '<div class="fr-box"><span class="fr-glyph han" lang="zh" aria-hidden="true">友</span><h2>'
      + esc(msg("empty")) + "</h2><p>" + esc(msg(data.rating_add ? "emptyHint" : "linkOnly")) + "</p>"
      + (data.rating_add ? button("", "rating", msg("openRating"), "ti-trophy") : "") + "</div>";
    return empty
      + section(msg("requests"), (waiting ? '<div class="fr-row"><button type="button" class="fr-tap" data-fr="age"><span class="fr-av" aria-hidden="true">?</span><span class="fr-nm">'
        + esc(msg("waitingShow")) + "</span>" + icon("ti-chevron-right") + "</button></div>" : "") + asks.map(function (p) {
        return row(p, "", button("pri sm", "add", msg("acceptShort"), "", refAttr(p)) + iconButton("remove", msg("decline"), "ti-x", refAttr(p)));
      }).join(""), waiting ? String(waiting + asks.length) : "")
      + section(root.rl().friends, friends.map(friendRow).join(""), msg("weekXp"))
      + section(msg("sent"), sent.map(function (p) {
        return row(p, esc(msg("waiting")), iconButton("remove", msg("cancelRequest"), "ti-x", refAttr(p)));
      }).join(""))
      + section(msg("byInvite"), invited.map(function (p) {
        return row(p, esc(inviteLabel(p)), button("sm", "add", msg("addShort"), "", refAttr(p)));
      }).join(""));
  }
  function renderScreen() {
    var host = $("#s-rating"), settling = !!host.querySelector("[aria-busy=true]");
    var off = data && !data.friends_on;
    host.innerHTML = '<div class="fr-head"><h1 class="rating-friends-heading">' + esc(root.rl().friends) + "</h1>"
      + iconButton("settings", root.pl().settings, "ti-settings", data ? "" : " disabled") + "</div>"
      + '<div class="fr-screen"><div class="fr-two">' + button("pri", "invite", msg("invite"), "qrcode")
      + (off ? "" : button("", "code", msg("enterCode"))) + "</div>" + body() + "</div>";
    if (settling && data) {
      host.classList.add("pwa-rating-settle");
      setTimeout(function () { host.classList.remove("pwa-rating-settle"); }, 220);
    }
  }
  function screen() {
    load(true);
    renderScreen();
    if (failed || data && !data.friends_on) loadInvited();
  }

  /* ---------- a person's sheet (today's rating profile) ---------- */
  function personActions(p) {
    var extra = refAttr(p);
    if (p.state === "friend") return '<div class="fr-is' + landed(p) + '">' + icon("user-check") + esc(msg("isFriend")) + "</div>";
    if (p.state === "asked") {
      return '<div class="fr-is wait' + landed(p) + '">' + icon("ti-clock") + esc(msg("asked")) + "</div>" + button("", "remove", msg("cancelRequest"), "", extra);
    }
    if (p.state === "asks_you") {
      return '<p class="fr-note">' + esc(msg("asksYou")) + '</p><div class="fr-two">' + button("", "remove", msg("decline"), "", extra)
        + button("pri", "add", msg("accept"), "", extra) + "</div>";
    }
    if (p.state === "blocked") return button("", "unblock", msg("unblock"), "", extra);
    // The age rule: such a learner adds only by a code or an invitation.
    if (!data.rating_add && !p.invite) return '<p class="fr-note">' + esc(msg("linkOnly")) + "</p>" + button("", "code", msg("enterCode"));
    return button("pri", "add", msg("add"), "ti-user-plus", extra);
  }
  function renderPerson() {
    var host = $("#upov-friend");
    if (!person || !host || !layerOpen("upov")) return;
    var more = $("#upov-more"), badges = $("#upov .badges");
    if (badges) badges.querySelectorAll(".fr-chip").forEach(function (chip) { chip.remove(); });
    more.innerHTML = "";
    if (!data) { host.innerHTML = failed ? "" : '<span class="fr-sk fr-act-sk" aria-hidden="true"></span>'; return; }
    if (!data.friends_on) { host.innerHTML = ""; return; }
    var p = byRef(person) || { person_ref: person, state: "none" };
    host.innerHTML = personActions(p);
    // Between two people with a block there are no challenges and no chat.
    var duel = $("#upov .upacts");
    if (duel) duel.style.display = p.state === "blocked" ? "none" : "";
    heroAvatar(p);
    if (p.state === "friend" && badges) {
      badges.insertAdjacentHTML("beforeend", (p.streak ? '<span class="bg fr-chip fr-streak">' + icon("ti-flame") + Number(p.streak) + "</span>" : "")
        + (p.studied_today ? '<span class="bg fr-chip fr-today">' + icon("ti-check") + esc(msg("studiedToday")) + "</span>" : ""));
    }
    if (p.state === "friend" || p.state === "asks_you") more.innerHTML = iconButton("more", msg("more"), "ti-dots");
  }
  /* course-v3.html calls this after it drew the profile of a rating row. */
  function attach(ref) {
    person = ref || null;
    if (!person) return;
    load();
    renderPerson();
  }
  /* A younger friend stands in the rating under another name (the age rule);
     their profile keeps the name this learner knows from the Friends list. */
  function named(row) {
    var p = row.ref && !row.me ? byRef(row.ref) : null;
    if (!p || !p.name || row.n.indexOf(p.name) === 0) return row;
    return Object.assign({}, row, { n: p.name, a: Array.from(p.name)[0].toUpperCase() });
  }
  function indexOf(ref) {
    root.sortRatingUsers();
    return root.ratingUsers.findIndex(function (u) { return u.ref === ref; });
  }
  /* The learner's chosen Panda replaces the letter, in the same box. */
  function heroAvatar(p) {
    var hero = $("#upov .uphero .av");
    if (!p.avatar_key || !hero || hero.classList.contains("fr-art-av")) return;
    hero.classList.remove("han");
    hero.classList.add("fr-art-av");
    hero.firstChild.replaceWith(doc.createRange().createContextualFragment(root.pwaAvatarArt(p.avatar_key)));
  }
  function openPerson(ref) {
    var p = byRef(ref), index = indexOf(ref);
    if (index >= 0) { root.openRatingUser(index, "rating"); return; }
    if (!p) return;
    // The weekly facts of the same sheet come with the rating.
    $("#upov").innerHTML = '<div class="uptop"><button type="button" class="upx hsk-native-back-duplicate" onclick="closeUserProfile()" aria-label="' + esc(root.commonMessage("action.back", "")) + '">'
      + icon("ti-arrow-left") + '</button><span></span><div id="upov-more"></div></div><div class="uphero"><div class="av">' + esc(Array.from(name(p))[0].toUpperCase())
      + '</div><div class="nm">' + esc(name(p)) + '</div><div class="badges"></div></div><div id="upov-friend"></div><div id="upov-rest" class="fr-rest" aria-hidden="true"><span class="fr-sk"></span><span class="fr-sk"></span></div>';
    $("#upov").classList.add("on");
    $("#upov").scrollTop = 0;
    attach(ref);
    root.loadLatestRating().then(function () { return indexOf(ref); }, function () { return -1; }).then(function (at) {
      if (person !== ref || !layerOpen("upov")) return;
      if (at >= 0) root.openRatingUser(at, "rating");
      else if ($("#upov-rest")) $("#upov-rest").remove();
    });
  }

  /* ---------- sheets ---------- */
  function sheet(html, cls) {
    root.App.openSheet('<div class="fr-sheet">' + html + "</div>");
    if (cls) $("#sheet").classList.add(cls);
  }
  function title(text) { return '<h2 class="fr-title">' + esc(text) + "</h2>"; }
  function qr(rows) {
    var size = rows.length, path = "";
    rows.forEach(function (line, y) {
      for (var x = 0; x < size; x++) if (line[x] === "1") path += "M" + (x + 2) + " " + (y + 2) + "h1v1h-1z";
    });
    return '<svg viewBox="0 0 ' + (size + 4) + " " + (size + 4) + '" shape-rendering="crispEdges" role="img" aria-label="QR"><path d="' + path + '"/></svg>';
  }
  function inviteStats() {
    var meta = root.referralMeta, joined = root.courseMessage("rating.referralJoined", ""), active = root.courseMessage("rating.referralActive", "");
    return meta.loaded && !meta.error ? "<span><b>" + Number(meta.joined || 0) + "</b> " + esc(joined) + "</span><span><b>"
      + Number(meta.active || 0) + "/" + Number(meta.required || 0) + "</b> " + esc(active) + "</span>" : "";
  }
  function openInvite(fallback) {
    if (!data) {
      // The sheet is there at once, in its final size; without an answer today's sheet takes its place.
      sheet(title(msg("invite")) + '<div class="fr-qr" aria-busy="true"><span class="fr-sk"></span></div>');
      load().then(function () {
        if (!layerOpen("sheet") || !$(".fr-qr[aria-busy]")) return;
        if (data && data.enabled) openInvite(fallback); else fallback();
      });
      return;
    }
    var invite = data.invite;
    sheet(title(msg("invite")) + '<div class="fr-qr">' + qr(invite.qr) + "<span>" + esc(invite.link.replace(/^https:\/\//, "")) + "</span></div>"
      + '<p class="fr-hint">' + esc(msg("scanHint")) + '</p><div class="fr-code"><span>' + esc(msg("code")) + "</span><b>" + esc(invite.code.toUpperCase()) + "</b>"
      + iconButton("copy", msg("copyCode"), "ti-copy") + "</div>" + button("pri", "share", msg("share"), "ti-share") + '<div class="fr-stats">' + inviteStats() + "</div>");
    loadInvited().then(function () { var stats = $(".fr-stats"); if (stats) stats.innerHTML = inviteStats(); });
  }
  function share() {
    var link = data.invite.link, text = root.courseMessage("rating.inviteFallbackShare", "");
    if (root.HskPwaInvite) root.HskPwaInvite.shareLink(link, text); else root.tgShareLink(link, text);
  }
  /* One small window with a year wheel. It starts at a year nobody chose, so the
     button waits for the first turn (or a tap on that year). */
  var YEAR_ROW = 48, YOUNGEST = 3, OLDEST = 110, YEAR_START = 20;
  function yearAt() { return Math.round($("#fr-year").scrollTop / YEAR_ROW); }
  function yearRow(year) { return year - (new Date().getFullYear() - OLDEST); }
  function showYear(chosen) {
    var wheel = $("#fr-year"), at = yearAt(), now = wheel.querySelector(".on"), next = wheel.children[at];
    if (!next) return;
    if (now !== next) {
      if (now) { now.classList.remove("on"); root.momentCue("tick"); }
      next.classList.add("on");
    }
    wheel.setAttribute("aria-valuenow", next.textContent);
    if (chosen) $('.fr-sheet [data-fr="tellage"]').disabled = false;
  }
  function pickYear(at) {
    var wheel = $("#fr-year"), calm = root.matchMedia && root.matchMedia("(prefers-reduced-motion:reduce)").matches;
    at = Math.max(0, Math.min(wheel.children.length - 1, at));
    // A tap or a key is an answer, also when it ends on the year the wheel began with.
    showYear(true);
    wheel.scrollTo({ top: at * YEAR_ROW, behavior: calm ? "auto" : "smooth" });
  }
  function openAge(ref) {
    var last = new Date().getFullYear(), pack = root.HSKCharacters, years = "", start = yearRow(last - YEAR_START);
    ageFor = ref || null; ageAsked = true;
    for (var year = last - OLDEST; year <= last - YOUNGEST; year++) years += '<span data-fr="year">' + year + "</span>";
    sheet('<div class="fr-panda" aria-hidden="true">' + (pack && pack.pandaWardrobe ? pack.pandaWardrobe("guide", "wave", true) : "") + "</div>"
      + title(msg("ageTitle")) + '<p class="fr-hint" id="fr-year-hint">' + esc(msg("ageHint")) + '</p><div class="fr-wheel"><div class="fr-year" id="fr-year" role="spinbutton" tabindex="0" aria-label="'
      + esc(msg("ageTitle")) + '" aria-describedby="fr-year-hint" aria-valuemin="' + (last - OLDEST) + '" aria-valuemax="' + (last - YOUNGEST) + '">' + years
      + '</div></div><p class="fr-error" id="fr-year-error" role="alert"></p>'
      + button("pri", "tellage", root.commonMessage("action.continue", ""), "", " disabled"), "friends-confirm");
    var wheel = $("#fr-year");
    wheel.scrollTop = start * YEAR_ROW;
    showYear(false);
    wheel.addEventListener("scroll", function () { showYear(yearAt() !== start); }, { passive: true });
  }
  function tellAge() {
    var wheel = $("#fr-year"), error = $("#fr-year-error"), submit = $('.fr-sheet [data-fr="tellage"]'), ref = ageFor;
    if (submit.disabled) return;
    submit.disabled = true; error.textContent = "";
    post("settings", { birth_year: Number(wheel.children[yearAt()].textContent) }).then(function (answer) {
      if (submit.isConnected) root.App.closeSheet();
      if (data) { data.age_needed = false; data.rating_add = answer.rating_add; }
      return load(true).then(function () {
        if (!answer.rating_add) root.toast(msg("linkOnly"), 2600);
        else if (ref) act("add", { ref: ref });
      });
    }).catch(function (problem) {
      report("save_unconfirmed", problem);
      if (submit.isConnected) { submit.disabled = false; error.textContent = msg("actionError"); }
    });
  }
  function openCodeSheet() {
    sheet(title(msg("codeTitle")) + '<input class="fr-input" id="fr-code" maxlength="80" autocomplete="off" autocapitalize="characters" spellcheck="false" enterkeyhint="search" aria-label="'
      + esc(msg("codeTitle")) + '" aria-describedby="fr-code-error"><p class="fr-error" id="fr-code-error" role="alert"></p>' + button("pri", "find", msg("find")));
    $("#fr-code").focus({ preventScroll: true });
  }
  function find() {
    var field = $("#fr-code"), error = $("#fr-code-error"), submit = $('.fr-sheet [data-fr="find"]');
    // A pasted link works too: the code is its last part.
    var match = /([0-9a-f]{8})\/?\s*$/i.exec(field.value);
    function say(problem) {
      error.textContent = problem || "";
      if (!problem) return;
      root.momentCue("no");
      field.classList.remove("shake");
      void field.offsetWidth; // the same mistake shakes again
      field.classList.add("shake");
    }
    if (!match) { say(msg("codeUnknown")); return; }
    submit.disabled = true;
    lookUp(match[1].toLowerCase()).then(function (problem) {
      if (submit.isConnected) { submit.disabled = false; say(problem); }
    });
  }
  /* Opens "add friend" for a code; resolves with a text when there is nobody to add. */
  function lookUp(code) {
    return post("person", { code: code }).then(function (answer) {
      if (answer.person.state === "self") return msg("codeOwn");
      found = { person: answer.person, code: code };
      root.momentCue("found");
      sheet('<div class="fr-found">' + avatar(answer.person) + title(name(answer.person)) + "</div>" + foundAction());
      return "";
    }, function (error) {
      if (error.code === "friends_off") { load(true); return msg("offTitle"); }
      if (error.code === "friend_not_found") return msg("codeUnknown");
      report("load_failed", error);
      return msg("actionError");
    });
  }
  function foundAction() {
    var state = found.person.state;
    if (state === "friend" || state === "asked") return personActions(found.person).replace(/<button.*$/, "");
    if (state === "blocked") return button("", "unblock", msg("unblock"), "", refAttr(found.person));
    return button("pri", "addfound", msg(state === "asks_you" ? "accept" : "add"), "ti-user-plus");
  }
  function openCode(code) {
    root.App.show("rating", "friends");
    lookUp(code).then(function (problem) { if (problem) root.toast(problem, 2600); });
  }
  /* Friend quests and friends' reminders wait for the first switch. */
  function toggle(key, label, hint) {
    var dead = key !== "friends_on" && !data.friends_on, on = !dead && !!data[key];
    return '<button type="button" class="fr-set" role="switch" aria-checked="' + on + '" data-fr="' + (on ? "off" : "on") + '" data-key="' + key + '"' + (dead ? " disabled" : "")
      + "><span>" + esc(label) + "<small>" + esc(hint) + '</small></span><span class="toggle' + (on ? " on" : "") + '"></span></button>';
  }
  function openSettings() {
    var blocked = people("blocked");
    sheet(title(root.pl().settings) + toggle("friends_on", root.rl().friends, msg("switchHint"))
      + ("quests_on" in data ? toggle("quests_on", root.courseMessage("quests.friendTitle", ""), msg("questSwitchHint")) + toggle("reminders_on", msg("remindSwitch"), msg("remindSwitchHint")) : "")
      + section(msg("blockedList"), blocked.map(function (p) {
        return '<div class="fr-row">' + avatar(p) + '<span class="fr-nm">' + esc(name(p)) + "</span>" + button("sm", "unblock", msg("unblock"), "", refAttr(p)) + "</div>";
      }).join("")), "friends-settings");
  }
  function change(key, on) {
    if (sending) return;
    sending = true;
    root.momentCue("tick");
    var inSheet = $("#sheet").classList.contains("friends-settings");
    var body = {};
    body[key] = on;
    post("settings", body).then(function () { return load(true); }).catch(function (error) {
      root.toast(msg("actionError"), 2400); report("save_unconfirmed", error);
    }).then(function () {
      sending = false;
      if (data && !data.friends_on) loadInvited();
      if (root.MAP && root.MAP.quests) root.refreshCourseProgress(true); // the week with a friend follows
      if (inSheet && $("#sheet").classList.contains("friends-settings")) openSettings();
    });
  }
  function more() {
    var p = byRef(person);
    if (!p) return;
    sheet(title(name(p)) + (p.state === "friend" ? '<button type="button" class="fr-set" data-fr="askremove">' + icon("user-x") + "<span>" + esc(msg("remove")) + "</span></button>" : "")
      + '<button type="button" class="fr-set danger" data-fr="askblock">' + icon("ban") + "<span>" + esc(msg("block")) + "</span></button>");
  }
  function confirm(action) {
    var p = byRef(person);
    if (!p) return;
    confirmed = { action: action, ref: person };
    sheet('<div class="fr-who">' + avatar(p) + "<span>" + esc(name(p)) + "</span></div>" + title(msg(action + "Ask")) + '<p class="fr-hint">' + esc(msg(action + "Hint")) + "</p>"
      + '<div class="fr-two">' + button("", "close", msg("no")) + button("pri", "confirm", msg(action === "block" ? "block" : "removeYes")) + "</div>", "friends-confirm");
  }

  /* ---------- wiring ---------- */
  function badge() {
    var count = data && data.friends_on ? people("asks_you").length + waitingCount() : 0;
    doc.querySelectorAll("[data-fr-count]").forEach(function (el) {
      el.hidden = !count;
      el.textContent = count > 9 ? "9+" : String(count);
    });
  }
  function paint() {
    if (screenOpen()) {
      if (!root.MAP.friends) { root._renderRatingContent(); return; }
      renderScreen();
      if (!pending && (failed && !data || data && !data.friends_on)) loadInvited();
      // Somebody waits: asked at once, but by itself only the first time.
      if (waitingCount() && !ageAsked && !layerOpen("sheet") && !layerOpen("upov")) openAge();
    }
    renderPerson();
    badge();
  }
  var ACTIONS = {
    open: function (el) { openPerson(el.dataset.ref); },
    invited: function (el) { person = null; root.openRatingUser(Number(el.dataset.index), "referrals"); },
    add: function (el) { add(el.dataset.ref); },
    age: function () { openAge(); },
    year: function (el) { pickYear(yearRow(Number(el.textContent))); },
    tellage: tellAge,
    remove: function (el) { act("remove", { ref: el.dataset.ref }); },
    unblock: function (el) {
      var again = $("#sheet").classList.contains("friends-settings");
      act("unblock", { ref: el.dataset.ref });
      if (again || layerOpen("sheet")) root.App.closeSheet();
    },
    addfound: function () { root.App.closeSheet(); act("add", { code: found.code }); },
    confirm: function () { root.App.closeSheet(); act(confirmed.action, { ref: confirmed.ref }); },
    askremove: function () { confirm("remove"); },
    askblock: function () { confirm("block"); },
    more: more,
    close: function () { root.App.closeSheet(); },
    retry: function () { failed = false; renderScreen(); load(true); },
    on: function (el) { change(el.dataset.key || "friends_on", true); },
    off: function (el) { change(el.dataset.key || "friends_on", false); },
    settings: openSettings,
    invite: function () { root.openInviteSheet(); },
    code: openCodeSheet,
    find: find,
    copy: function () { root.momentCue("tick"); root.copyText(data.invite.code.toUpperCase()); },
    share: share,
    rating: function () { root.App.show("rating"); }
  };
  doc.addEventListener("click", function (event) {
    var el = event.target.closest && event.target.closest("[data-fr]");
    if (el && ACTIONS[el.dataset.fr]) ACTIONS[el.dataset.fr](el);
  }, true); // the sheet keeps its clicks from bubbling
  doc.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && event.target.id === "fr-code") { event.preventDefault(); find(); }
    if (event.target.id === "fr-year") {
      var by = { ArrowDown: 1, ArrowUp: -1, PageDown: 10, PageUp: -10 }[event.key];
      if (by) { event.preventDefault(); pickYear(yearAt() + by); }
      if (event.key === "Enter") { event.preventDefault(); tellAge(); }
    }
  });

  root.loadCues(); // the first press must already sound
  root.HskFriends = Object.freeze({
    screen: screen, attach: attach, named: named, invite: openInvite, openCode: openCode,
    counts: function () { load(); badge(); },
    refresh: function () { return load(true).then(function () { return !failed; }); }
  });
})(window);
