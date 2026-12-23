/* Quests: one module for the Telegram Mini App and the learner PWA.
 *
 * course-v3.html loads it only when the verified map has a `quests` block;
 * without that every screen stays as it was. The day's list is the plan card
 * of the map (`MAP.today`): this module only draws the chest that waits there
 * and opens it. The page behind the tile holds the month and the week, which a
 * friend can share instead of the Panda (openspec/changes/course-friends). The
 * server decides every state and reward, and who can study with whom.
 */
(function (root) {
  "use strict";
  if (!root || root.HskQuests) return;
  var doc = root.document;
  var page = null, over = null, opening = false, ticker = 0, after = null;
  var mate = null, sending = false, picked = "", said = 0; // the friend of the chest that opens, a command under way, the choice in a sheet
  var PAPER = "#FDF9F0", strip = ""; // the course's own colour of the strip above the page, and ours while a layer is open
  var seen = {}, chestSeen = null, points = false, plus = false; // what the learner has already watched move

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
  /* The chest of a week with a friend has their word on its lock. */
  var FRIEND_CHEST = CHEST.replace(/<rect x="62".*(?=<\/svg>)/, '<rect x="56" y="42" width="48" height="48" rx="13" fill="#F4B92E"/><rect x="62" y="48" width="36" height="36" rx="8" fill="#8E2620"/>'
    + '<text class="han" lang="zh" x="80" y="75" text-anchor="middle" font-size="26" font-weight="700" fill="#FFE3A0">友</text>');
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
    if (mate) return stage('<g class="' + (kind ? "qs-pop" : "qs-shake") + '"><g transform="translate(4 30) scale(1.2)">' + (kind ? openChestArt(prize) : inner(FRIEND_CHEST)) + "</g></g>") + duo(mate);
    return stage('<ellipse cx="100" cy="208" rx="86" ry="8" opacity=".14"/>' + (kind
      ? '<g class="qs-joy">' + joy(ARMS_UP) + '</g><g class="qs-pop"><g transform="translate(20 84)">' + openChestArt(prize) + "</g></g>"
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
    return stage(joy() + '<path d="M76 98Q46 106 49 142M124 98Q154 106 151 142" fill="none" stroke="' + INK + '" stroke-width="13" stroke-linecap="round"/><g class="qs-stamp"><g transform="translate(43 95) scale(.95)">' + medal(key, true) + "</g></g>" + paw(50, 147, 70) + paw(150, 147, -70));
  }
  /* Around the chest: stars that drift while it is closed and burst when it opens (never over the Panda's face), a ring
     of light, the flying coins. */
  function around(coins) {
    var html = '<i class="qs-ring"></i>', i;
    for (i = 0; i < 12; i++) html += '<i class="qs-star" style="--a:' + (52 + i * 23) + "deg;--far:" + (38 + (i * 7) % 16) + "%;--i:" + i + '"></i>';
    for (i = 0; i < coins; i++) html += '<i class="qs-coin" style="--i:' + i + ";--x:" + ((i % 2 ? 1 : -1) * (6 + (i * 5) % 14)) + '%"><svg viewBox="0 0 40 42">' + coin(20, 19, 18) + "</svg></i>";
    return '<div class="qs-fx" aria-hidden="true">' + html + "</div>";
  }
  /* A learner: a plain silhouette in their own colour. */
  var LEARNER = '<svg viewBox="0 0 100 107"><path d="M50 8c17 0 28 11 28 29v5c4 0 7 3 7 8s-3 8-8 8c-3 13-13 21-27 21s-24-8-27-21c-5 0-8-3-8-8s3-8 7-8v-5C22 19 33 8 50 8z"/><path d="M40 74h20v13c14 1 23 11 27 29H13c4-18 13-28 27-29z"/></svg>';
  function figure(kind) { return LEARNER.replace("<svg", '<svg class="qs-' + kind + '"'); }
  /* People who study together are shown by themselves, never by the Panda. */
  function nameOf(p) { return p.name || "HSK Student"; }
  function avatar(p) {
    return '<span class="qs-av' + (p.avatar_key ? " art" : "") + '" aria-hidden="true">' + (p.avatar_key ? root.pwaAvatarArt(p.avatar_key) : esc(Array.from(nameOf(p))[0].toUpperCase())) + "</span>";
  }
  function myself() { var me = root.PROF || {}; return { name: me.avatar || "学", avatar_key: me.avatar_key }; }
  function duo(p) {
    return '<span class="qs-duo"><span>' + avatar(myself()) + "<b>" + esc(root.courseMessage("you", "")) + "</b></span><span>" + avatar(p) + "<b>" + esc(nameOf(p)) + "</b></span></span>";
  }
  /* The lines a friend's reminder can say: the Chinese is met early in HSK 1, the picture says the mood. */
  function sticker(art) { return '<svg viewBox="0 0 64 64" aria-hidden="true">' + art + "</svg>"; }
  function part(d, fill) { return '<path d="' + d + '" fill="' + fill + '"/>'; }
  var LINES = [
    ["go", "加油！", "jiāyóu", part("M31 3c3 13 20 19 20 37a19.5 19.5 0 0 1-39 0c0-9 5-14 9-19 0 6 2 9 5 10 0-10 1-19 5-28z", "#F26B3A") + part("M32 29c2 7 10 10 10 18a10.5 10.5 0 0 1-21 0c0-8 8-10 11-18z", "#FFC93C") + part("M32 43c1 4 4 5 4 9a4.5 4.5 0 0 1-9 0c0-4 4-5 5-9z", "#FFF1C2")],
    ["together", "一起学习吧！", "yìqǐ xuéxí ba", part("M4 15h56v38H36l-4 4-4-4H4z", "#C23A32") + part("M8 11c9-3 18-2 24 4v37c-6-5-15-6-24-3z", "#FFF8E8") + part("M56 11c-9-3-18-2-24 4v37c6-5 15-6 24-3z", "#F2E4C6")
      + '<path d="M13 21c5-1 9 0 13 2M13 29c5-1 9 0 13 2M13 37c5-1 9 0 13 2M51 21c-5-1-9 0-13 2M51 29c-5-1-9 0-13 2M51 37c-5-1-9 0-13 2" stroke="#C9AE7C" stroke-width="2.6" fill="none" stroke-linecap="round"/>'],
    ["great", "太好了！", "tài hǎo le", part("M32 5c2 0 3 1 4 3l6 12 13 2c4 1 5 5 2 8l-9 9 2 14c0 4-3 6-7 4l-11-6-11 6c-4 2-7 0-7-4l2-14-9-9c-3-3-2-7 2-8l13-2 6-12c1-2 2-3 4-3z", "#FFC23A") + part("M32 5c2 0 3 1 4 3l6 12 13 2c4 1 5 5 2 8l-9 9 2 14c0 4-3 6-7 4l-11-6z", "#F0A41C")
      + '<path d="M19 27l7-1 3-7" stroke="#FFF1C2" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'],
    ["waiting", "我等你。", "wǒ děng nǐ", '<path d="M24 5c-5 5 4 8 0 14M36 5c-5 5 4 8 0 14" stroke="#B9AD98" stroke-width="3.6" fill="none" stroke-linecap="round"/>' + part("M8 25h44c1 17-5 27-16 28H24C13 52 7 42 8 25z", "#2E9E6B") + part("M8 25h44l-1 7H9z", "#C98A3A") + part("M16 56h28c0 3-3 5-6 5H22c-3 0-6-2-6-5z", "#1F7A51") + part("M24 40c4-4 8-4 12 0-4 4-8 4-12 0z", "#DFF3E7")]
  ];
  function says(line) { return msg("say" + line[0].charAt(0).toUpperCase() + line[0].slice(1)); }
  var BELL = sticker('<g transform="rotate(12 32 32)">' + part("M32 8c12 0 17 9 17 19 0 10 3 13 6 17H9c3-4 6-7 6-17C15 17 20 8 32 8z", "#FFC23A") + part("M32 8c12 0 17 9 17 19 0 10 3 13 6 17H36c4-8 4-28-4-36z", "#F0A41C") + part("M25 47h14c0 5-3 8-7 8s-7-3-7-8z", "#B47A08")
    + '</g><path d="M5 20c0-6 3-10 7-13M59 26c1-5 0-9-2-13" stroke="#8FC7EC" stroke-width="3.4" fill="none" stroke-linecap="round"/>');
  function snow(key) {
    if (["12", "01", "02"].indexOf(String(key).slice(5, 7)) < 0) return "";
    return '<svg class="qs-snow" viewBox="0 0 190 120" fill="currentColor" aria-hidden="true">' + [[58, 48, 2.6], [70, 22, 2], [52, 84, 2.2], [96, 12, 2.6], [132, 8, 1.8], [176, 26, 2.6], [182, 62, 2.2], [168, 92, 1.8], [30, 64, 1.6]].map(function (dot) {
      return '<circle cx="' + dot[0] + '" cy="' + dot[1] + '" r="' + dot[2] + '" opacity=".85"/>';
    }).join("") + "</svg>";
  }

  /* ---------- the tile and the chest of the plan card on Course ---------- */
  function paintCourse() {
    var dock = $("#s-course .qst-dock"), q = quests(), asks = q ? invites(q) : [], ready = !!q && q.week.chest === "ready", waiting = asks.length + (ready ? 1 : 0);
    if (dock) dock.innerHTML = !q ? "" : '<button type="button" class="qst' + (plus ? " bump" : "") + '" onclick="HskQuests.open()" aria-label="'
      + esc(msg("title", { month: month(q.month.month) }) + (ready ? ". " + msg("open") : "") + asks.map(function (p) { return ". " + msg("friendCalls", { name: nameOf(p) }); }).join("")) + '"><span class="qst-in" aria-hidden="true">' + CHEST + "<b>" + esc(msg("tile")) + "</b></span>"
      + (waiting ? '<span class="qst-n" aria-hidden="true">' + waiting + "</span>" : "") + (plus ? '<span class="qst-plus" aria-hidden="true">+1</span>' : "") + root.newTag("quests") + "</button>";
    doc.querySelectorAll("#s-course .tgo-chest .qs-art").forEach(function (el) { el.innerHTML = CHEST; });
    var gift = $("#s-course .tnode.gift");
    var waits = q && q.chest ? q.chest.day + q.chest.chest : "";
    if (gift) {
      gift.innerHTML = CHEST;
      gift.classList.add("drawn");
      if (chestSeen !== null && waits !== chestSeen) gift.classList.add("arrive"); // earned just now
    }
    if (q) chestSeen = waits;
    /* The day's first lesson after a day with a lesson: its step in the plan says so. */
    var lesson = q && q.double && q.double.state === "ready" && root.MAP.today
      ? root.MAP.today.tasks.findIndex(function (task) { return task.type === "continue_lesson" && !task.done; }) : -1;
    ["#s-course .tpath .tnode", ".rl-task"].forEach(function (steps) {
      var step = doc.querySelectorAll(steps)[lesson];
      if (!step || step.querySelector(".qs-x2")) return;
      step.insertAdjacentHTML("beforeend", '<b class="qs-x2">2×</b>');
      if (step.hasAttribute("aria-label")) step.setAttribute("aria-label", step.getAttribute("aria-label") + ", 2× XP");
    });
  }

  /* ---------- the page: the month and the week, never the day's tasks ---------- */
  function time(part) {
    return part.seconds_left > 0 ? '<span class="qs-time"><i class="ti ti-clock" aria-hidden="true"></i>' + esc(left(part)) + "</span>" : "";
  }
  /* The number is drawn twice so that it stays readable over the fill and over the empty part. */
  function bar(parts, goal) {
    var sum = Math.min(goal, parts.reduce(function (all, part) { return all + part[1]; }, 0)), text = sum + " / " + goal;
    return '<div class="qs-bar" role="progressbar" aria-valuemin="0" aria-valuemax="' + goal + '" aria-valuenow="' + sum + '"><div class="qs-fill">' + parts.map(function (part) {
      return '<i class="' + part[0] + '" style="width:' + Math.min(100, part[1] / goal * 100) + '%"></i>';
    }).join("") + "</div><span>" + text + '</span><span aria-hidden="true" style="clip-path:inset(0 ' + (100 - sum / goal * 100) + '% 0 0)">' + text + "</span></div>";
  }
  function share(kind, name, xp, note, look) {
    return '<div class="qs-share"><u class="' + kind + '" aria-hidden="true"></u><b>' + esc(name) + (note ? "<small" + (look ? ' class="' + look + '"' : "") + ">" + note + "</small>" : "") + "</b><em>" + xp + " XP</em></div>";
  }
  function invites(q) { return q.friends && q.friends.invites || []; }
  function button(action, label, look, art) {
    return '<button type="button" class="qs-btn' + (look ? " " + look : "") + '" onclick="HskQuests.' + action + '()">' + (art ? '<span class="qs-ic" aria-hidden="true">' + art + "</span>" : "") + esc(label) + "</button>";
  }
  function scene(second) { return '<div class="qs-scene' + (second ? "" : " two") + '" aria-hidden="true"><i>' + figure("me") + "</i><i>" + (second || figure("mate")) + "</i></div>"; }
  /* The learner's week: with a friend, with a friend's question, or with the Panda. */
  function week(q) {
    var w = q.week, asks = invites(q)[0], friend = w.friend, offers = q.friends || {}, html = "", second;
    if (asks) return head(msg("friendTitle"), w) + scene() + '<p class="qs-goal wide">' + esc(msg("friendCalls", { name: nameOf(asks) })) + "<small>" + esc(msg("friendTill", { n: asks.goal })) + "</small></p>"
      + '<div class="qs-two">' + button("decline", root.courseMessage("friends.decline", ""), "light") + button("accept", root.courseMessage("friends.accept", "")) + "</div>";
    if (friend) {
      var full = w.me + friend.xp >= w.goal, done = w.chest !== "locked";
      html = head(msg("friendTitle"), w) + scene() + '<p class="qs-goal">' + esc(done ? msg("friendDone") : full ? msg("friendFull") : msg("friendGoal", { n: w.goal })) + "</p>";
      second = share("mate", nameOf(friend), friend.xp, friend.studied_today ? '<i class="ti ti-check" aria-hidden="true"></i>' + esc(root.courseMessage("friends.studiedToday", "")) : "", "on");
      if (full && !done) second += '</div><div class="qs-lead">' + esc(friend.xp ? msg("friendYourTurn") : msg("friendLeft", { name: nameOf(friend) }));
    } else {
      html = head(msg("week"), w) + scene(crop(panda("happy"), "8 0 84 90")) + '<p class="qs-goal">' + esc(msg("weekGoal", { n: w.goal })) + "</p>";
      second = share("mate", msg("panda"), w.panda, esc(msg("pace", { n: w.pace })));
    }
    return html + '<div class="qs-line">' + bar([["me", Math.min(w.me, w.goal)], ["mate", friend ? friend.xp : w.panda]], w.goal) + '<span class="qs-end ' + w.chest + '">' + (friend ? FRIEND_CHEST : CHEST) + "</span></div>"
      + '<div class="qs-shares">' + share("me", root.courseMessage("you", ""), w.me) + second + "</div>"
      + (w.chest === "ready" ? button("openWeek", msg("open")) : w.chest === "opened" ? '<span class="qs-said">' + esc(msg("opened")) + "</span>" : "")
      + (friend && friend.can_nudge ? button("remind", msg("nudge"), "light", BELL) : "")
      + (offers.waiting ? '<div class="qs-wait"><i class="ti ti-clock" aria-hidden="true"></i><span>' + esc(msg("friendWaits", { name: nameOf(offers.waiting) })) + '</span><button type="button" onclick="HskQuests.cancelOffer()" aria-label="' + esc(msg("friendCancel")) + '"><i class="ti ti-x" aria-hidden="true"></i></button></div>'
        : offers.can_offer ? button("choose", msg("friendStart"), "", '<i class="ti ti-users"></i>') : "");
  }
  function head(title, part) { return '<div class="qs-sec"><h2>' + esc(title) + "</h2>" + time(part) + "</div>"; }
  /* A lesson today doubles the first lesson of tomorrow. */
  function doubled(q) {
    var d = q.double;
    return d ? '<div class="qs-double ' + d.state + '"><b class="qs-x2" aria-hidden="true">2×</b><span>' + esc(msg({ earn: "doubleEarn", locked: "doubleLocked", ready: "doubleReady" }[d.state])) + "</span>" + (d.state === "ready" ? time(d) : "") + "</div>" : "";
  }
  function body() {
    var q = quests(), m = q.month;
    return '<div class="qs-band">' + snow(m.month) + '<div class="qs-top"><button type="button" class="qs-back hsk-native-back-duplicate" onclick="HskQuests.close()" aria-label="'
      + esc(root.courseMessage("pwaProgress.back", "")) + '"><i class="ti ti-arrow-left" aria-hidden="true"></i></button><div><h1 id="qs-title" tabindex="-1">' + esc(msg("title", { month: month(m.month) })) + "</h1>" + time(m) + "</div></div>"
      + '<div class="qs-box"><div class="qs-peek" aria-hidden="true"><span>' + crop(looking(-1.3, 1.6), "10 3 80 68") + '</span><i></i><i></i></div><p class="qs-goal">' + esc(msg("monthGoal", { n: m.goal })) + '</p><div class="qs-line">'
      + bar([["mate", Math.min(m.opened, m.goal)]], m.goal) + '<svg class="qs-end round" viewBox="0 0 120 120" aria-hidden="true">' + medal(m.month, m.opened >= m.goal) + "</svg></div></div></div>"
      + '<div class="qs-week">' + week(q) + doubled(q) + "</div>";
  }
  function refresh() {
    paintCourse();
    if (!page) return;
    if (!quests()) { close(); return; } // closed for this learner while the page was open
    var held = doc.activeElement && page.contains(doc.activeElement);
    page.innerHTML = body();
    if (held) page.querySelector("#qs-title").focus({ preventScroll: true });
    if (!over) grow();
  }
  /* A bar moves from where the learner last saw it, one after another, and rings when it stops. */
  function grow() {
    var q = quests(), turn = 0, w = q.week, friend = w.friend;
    [["month", q.month.month, q.month.opened, q.month.goal], ["week", w.start + (friend ? friend.person_ref : ""), w.me + (friend ? friend.xp : w.panda), w.goal]].forEach(function (row, index) {
      var now = Math.min(1, row[2] / row[3]), before = seen[row[0]], bar = page.querySelectorAll(".qs-bar")[index];
      if (!bar) return; // a friend's question stands there
      var from = before && before.of === row[1] ? before.at : 0;
      seen[row[0]] = { of: row[1], at: now };
      if (now <= from || root.fxOff()) return;
      var wait = turn++ * 560, shown = page;
      bar.parentNode.style.cssText = "--from:" + (100 - from * 100) + "%;--to:" + (100 - now * 100) + "%;--wait:" + wait + "ms";
      bar.parentNode.classList.add("grow");
      root.setTimeout(function () { if (page && page === shown && !over) root.momentCue(now < 1 ? "fill" : "full"); }, wait);
    });
  }
  /* When the learner's week or month ends, ask what is true now. */
  function outdated() {
    var q = quests();
    return !!q && (secondsOf(q.month) <= 0 || (q.week.seconds_left > 0 && secondsOf(q.week) <= 0));
  }
  var FRESH_MS = 60000;
  function tick() {
    if (outdated()) root.refreshCourseProgress();
    else if (!over && quests()) refresh();
  }
  /* The strip with the clock is outside the page on an installed iPhone, and the header is Telegram's own:
     both take the colour that this screen has at its top, and the course gets its own colour back. */
  function tint(again) {
    var layer = over || page, band = page && page.querySelector(".qs-band"), colour = "";
    if (layer) colour = root.getComputedStyle(layer).getPropertyValue(over ? "--qs-top" : band && band.getBoundingClientRect().bottom <= 0 ? "--paper" : "--qs-band").trim();
    if (colour === strip && again !== true) return;
    var optin = root.HskPwaOptin, meta = $('meta[name="theme-color"]');
    if (!strip && colour && optin && optin.retint) optin.retint(); // the reminder band lets go of the strip first
    strip = colour;
    if (meta) meta.setAttribute("content", colour || PAPER);
    doc.documentElement.style.setProperty("--qs-strip", colour || PAPER);
    if (colour) { try { if (root.tg) root.tg.setHeaderColor(colour); } catch (_) {} }
    else {
      root.syncCourseTelegramChrome();
      if (optin && optin.retint) optin.retint();
    }
  }
  function behindLayer() {
    [$("#s-course"), $("#nav")].forEach(function (el) { if (el) el.inert = !!(page || over); });
    if (page) page.inert = !!over;
    doc.documentElement.classList.toggle("qs-open", !!(page || over));
    doc.removeEventListener("keydown", onKey);
    if (page || over) doc.addEventListener("keydown", onKey);
    root.NavBack.sync();
    tint();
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
    page.addEventListener("scroll", tint, { passive: true });
    doc.body.appendChild(page);
    behindLayer();
    ticker = root.setInterval(tick, 30000);
    refresh();
    // A friend's part moves without this learner.
    if (outdated() || (quests().friends || quests().week.friend) && Date.now() - quests().seenAt > FRESH_MS) root.refreshCourseProgress();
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
  function show(look, texts, art, fx) {
    if (!over) {
      over = doc.createElement("section");
      over.id = "qs-over";
      over.setAttribute("role", "dialog");
      over.setAttribute("aria-modal", "true");
      doc.body.appendChild(over);
      behindLayer();
    }
    over.className = look + (fx === undefined || root.fxOff() ? "" : texts.length ? " go" : " wait");
    over.innerHTML = '<div class="qs-txt">' + texts.map(function (text) { return "<b>" + esc(text) + "</b>"; }).join("") + '</div><div class="qs-art">' + (fx === undefined || root.fxOff() ? "" : around(fx)) + art + '</div><div class="qs-foot">'
      + (texts.length ? '<button type="button" class="qs-btn" onclick="HskQuests.back()">' + esc(root.chestT().cont) + "</button>" : "") + "</div>";
    over.setAttribute("aria-label", texts.join(", ") || msg("open"));
    tint();
    if (texts.length) over.querySelector(".qs-btn").focus({ preventScroll: true });
  }
  function leave() {
    if (!over) return;
    over.remove();
    over = null;
    behindLayer();
    if (points && !page && !root.fxOff()) {
      plus = true; // the month's tile takes the chest
      root.setTimeout(function () { plus = false; paintCourse(); }, 1100);
      root.momentCue("gain");
    }
    points = false;
    mate = null;
    root.renderCourse(); // the card, the chips and the tile follow the answer
    refresh();
  }
  /* Back and the button: a sheet over the page first; then the reward, the badge, and where the learner was. */
  function sheetOpen() { return !over && !!page && $("#sheet").classList.contains("on"); }
  function back() {
    if (sheetOpen()) root.App.closeSheet();
    else if (over) {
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
  /* The number climbs with the coins: they leave the chest 70 ms apart and need 320 ms to reach it. */
  function count(xp, steps) {
    var number = over.querySelector("[data-xp]"), shown = over;
    function say(step) { if (over === shown && number.isConnected) number.textContent = "+" + Math.round(xp * step / steps) + " XP"; }
    number.textContent = "+0 XP";
    for (var step = 1; step <= steps; step++) root.setTimeout(say, COIN_MS + 70 * (step - 1), step);
  }
  function reveal(answer) {
    var freeze = false, xp = 0;
    var texts = answer.rewards.map(function (reward) {
      if (reward.type === "freeze") { freeze = true; return root.chestT().freeze; }
      xp += Number(reward.value);
      return "+" + Number(reward.value) + " XP";
    });
    var coins = xp ? xp > 5 ? 9 : 5 : 0, wait = root.fxOff() ? 0 : COIN_MS;
    after = answer.badge ? function () {
      show("red", [msg("badge", { month: month(answer.badge) })], badgeStage(answer.badge), 0);
      root.setTimeout(root.momentCue, root.fxOff() ? 0 : STAMP_MS, "badge");
    } : null;
    show(freeze && !xp ? "ice" : "", texts, chestStage(freeze ? xp ? "both" : "freeze" : "xp"), coins);
    texts.forEach(function (text, index) { if (/ XP$/.test(text)) over.querySelectorAll(".qs-txt b")[index].setAttribute("data-xp", ""); });
    root.momentCue("open");
    if (coins && !root.fxOff()) count(xp, coins);
    if (coins) root.setTimeout(root.momentCue, wait, coins > 5 ? "treasure" : "pour");
    if (freeze) root.setTimeout(root.momentCue, wait + (coins ? 420 : 0), "ice");
  }
  var COIN_MS = 320, STAMP_MS = 170, KNOCK_MS = 850, HOLD_MS = 50;
  /* Knocks in the ear and in the hand until the lid opens; returns what ends them. */
  function knock() {
    if (root.fxOff()) return function () {};
    var stop = root.HSKCues ? root.HSKCues.play("rattle", 200) : function () {}, hand = root.setInterval(function () { root.haptic("light"); }, 200);
    root.haptic("light");
    return function () { stop(); root.clearInterval(hand); };
  }
  function post(command, body) {
    var controller = typeof AbortController === "function" ? new AbortController() : null;
    return root.boundedSectionRequest(root._apiPost("/api/v3/quests/" + command, body, controller ? { signal: controller.signal } : {})
      .then(function (response) {
        return response.json().then(function (answer) {
          if (response.ok && answer && answer.ok) return answer;
          var error = new Error("quests");
          error.status = response.status;
          throw error;
        }, function (error) { error.status = response.status; throw error; });
      }), controller);
  }
  function unsaved(error) {
    root.toast(root.serverSaveErrorText(), 2200);
    if (root.HskDiag) root.HskDiag.report("learning_rewards", "save_unconfirmed", "course_v3", error.status >= 400 ? error.status : error);
  }
  /* The closed chest shakes while the server answers, then opens by itself. */
  function take(chest, day) {
    if (opening) return;
    var map = root.MAP, scope = root.localUserScope(), started = Date.now();
    opening = true;
    mate = chest === "week" ? map.quests.week.friend || null : null;
    show("", [], chestStage(""), 0);
    var quiet = knock();
    post("chest", { chest: chest, day: day }).then(function (answer) {
      return new Promise(function (resolve) {
        if (root.fxOff()) { resolve(answer); return; }
        // A breath of silence before the lid flies up.
        root.setTimeout(function () {
          quiet();
          if (over) over.classList.add("hold");
          root.setTimeout(resolve, HOLD_MS, answer);
        }, Math.max(0, KNOCK_MS - (Date.now() - started)));
      });
    }).then(function (answer) {
      opening = false;
      if (root.localUserScope() !== scope || !root.MAP) { leave(); return; }
      var had = map.quests && map.quests.month.opened;
      if (root.MAP === map) adopt(answer); else root.refreshCourseProgress(true); // another level was loaded meanwhile
      points = !answer.badge && root.MAP === map && map.quests.month.opened > had;
      reveal(answer);
    }).catch(function (error) {
      opening = false;
      quiet();
      leave();
      // The day or the plan changed meanwhile: show what is true now.
      if (error.status === 404 || error.status === 409) { root.refreshCourseProgress(true); return; }
      unsaved(error);
    });
  }
  function openChest() { var q = quests(); if (q && q.chest) take(q.chest.chest, q.chest.day); }
  function openWeek() { var q = quests(); if (q && q.week.chest === "ready") take("week", q.week.start); }

  /* ---------- the week with a friend: the question, the answer, the reminder ---------- */
  function friend(action, extra, done) {
    if (sending || !quests()) return;
    var map = root.MAP, scope = root.localUserScope();
    sending = true;
    post("friend", Object.assign({ action: action }, extra)).then(function (answer) {
      if (root.localUserScope() !== scope || !root.MAP) return;
      if (answer.quests) root.MAP.quests = answer.quests;
      if (root.MAP !== map || root.PROGRESS_REFRESH) root.refreshCourseProgress(true); // an older read is on its way
      done(answer);
    }).catch(function (error) {
      if (root.localUserScope() !== scope) return;
      if ($("#sheet .qs-sheet")) root.App.closeSheet();
      if (error.status !== 404 && error.status !== 409) { unsaved(error); return; }
      // The friend is taken, or the week is ending: show what is true now.
      root.toast(msg("friendNotNow"), 2200);
      root.refreshCourseProgress(true);
    }).then(function () { sending = false; });
  }
  function settled(text) {
    return function () {
      if ($("#sheet .qs-sheet")) root.App.closeSheet();
      refresh();
      if (page && !page.contains(doc.activeElement)) page.querySelector("#qs-title").focus({ preventScroll: true });
      if (text) { root.momentCue("ask"); root.toast(text, 2200); }
    };
  }
  function sheet(html, name) { root.App.openSheet('<div class="qs-sheet ' + name + '">' + html + "</div>"); }
  function choose() {
    sheet("<h2>" + esc(msg("friendWho")) + '</h2><div class="qs-who" role="radiogroup" aria-labelledby="hsk-sheet-title" aria-busy="true"><span class="qs-sk"></span><span class="qs-sk"></span></div>', "who");
    friend("partners", {}, function (answer) {
      var list = $("#sheet .qs-who");
      if (!list) return;
      if (!answer.people.length) { settled(msg("friendNotNow"))(); root.refreshCourseProgress(true); return; }
      picked = answer.people[0].person_ref;
      list.removeAttribute("aria-busy");
      list.innerHTML = answer.people.map(function (p) {
        return '<button type="button" role="radio" class="qs-pick" aria-checked="' + (p.person_ref === picked) + '" data-ref="' + esc(p.person_ref) + '" onclick="HskQuests.pick(this)">' + avatar(p) + "<span>" + esc(nameOf(p)) + '<small>' + (p.streak ? '<i class="ti ti-flame" aria-hidden="true"></i>' + Number(p.streak) : "")
          + (p.studied_today ? '<em><i class="ti ti-check" aria-hidden="true"></i>' + esc(root.courseMessage("friends.studiedToday", "")) + "</em>" : "") + '</small></span><i class="ti ti-check" aria-hidden="true"></i></button>';
      }).join("");
      list.insertAdjacentHTML("afterend", button("offer", msg("friendOffer")));
    });
  }
  /* One choice of a radio group: the friend, or the line of the reminder. */
  function pick(el) {
    el.parentNode.querySelectorAll("[role=radio]").forEach(function (other) { other.setAttribute("aria-checked", String(other === el)); });
    root.momentCue("tick");
    if (el.dataset.ref) picked = el.dataset.ref;
    else { said = Number(el.dataset.line); $("#sheet .qs-say").innerHTML = bubble(); }
  }
  function bubble() {
    var line = LINES[said];
    return '<div class="qs-bubble" aria-live="polite">' + sticker(line[3]) + '<div><b class="han" lang="zh">' + line[1] + '</b><i lang="zh-Latn">' + line[2] + "</i><span>" + esc(says(line)) + "</span></div></div>" + avatar(myself());
  }
  function remind() {
    said = 0;
    sheet("<h2>" + esc(msg("nudgeTitle")) + '</h2><div class="qs-say">' + bubble() + '</div><div class="qs-lines" role="radiogroup" aria-labelledby="hsk-sheet-title">' + LINES.map(function (line, i) {
      return '<button type="button" role="radio" aria-checked="' + !i + '" data-line="' + i + '" aria-label="' + esc(line[1] + " " + says(line)) + '" onclick="HskQuests.pick(this)">' + sticker(line[3]) + "</button>";
    }).join("") + "</div>" + button("nudge", msg("nudgeSend")) + '<button type="button" class="qs-later" onclick="App.closeSheet()">' + esc(msg("nudgeLater")) + "</button>", "nudge");
  }
  /* The two stand by their chest: the shared week has begun. */
  function begin(answer) {
    if (!answer.started) { settled("")(); return; }
    mate = answer.started;
    show("begin", [msg("friendBegan")], chestStage(""));
    over.querySelector(".qs-btn").textContent = msg("friendSee");
    root.momentCue("friends");
  }
  function answerWith(action, done) { var p = quests() && invites(quests())[0]; if (p) friend(action, { person_ref: p.person_ref }, done); }

  root.loadCues(); // the first press must already sound
  root.HskQuests = { open: open, close: close, back: back, openChest: openChest, openWeek: openWeek, refresh: refresh, tint: tint, backTarget: function () { return sheetOpen() ? $("#sheet") : over || page; },
    choose: choose, pick: pick, remind: remind, offer: function () { friend("offer", { person_ref: picked }, function (answer) { if (answer.started) { root.App.closeSheet(); begin(answer); } else settled(msg("friendOffered"))(); }); },
    nudge: function () { friend("nudge", { line: LINES[said][0] }, settled(msg("nudgeSent"))); }, cancelOffer: function () { friend("cancel", {}, settled("")); },
    decline: function () { answerWith("decline", settled("")); }, accept: function () { answerWith("accept", begin); } };
})(window);
