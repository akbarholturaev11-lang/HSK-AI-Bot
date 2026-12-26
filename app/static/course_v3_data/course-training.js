/* Trenirovka: the voice call and every practice tool on one tab, for the
 * Telegram Mini App and the learner PWA.
 *
 * course-v3.html loads it only when the map says this learner has the new tabs
 * (`training`); without that Practice and AI Voice stay as they were. The page
 * draws the cards and opens the same tools through the same App calls, so their
 * limits, results and measurement do not change. The look is the approved mock
 * in docs/learning-retention/story-series/prototype.
 */
(function (root) {
  "use strict";
  if (!root || root.HskTraining) return;
  var LINE = "#2b1d18", drawn = {};
  var HANZI = 'font-family="PingFang SC,Hiragino Sans GB,Noto Sans SC,sans-serif" font-weight="700" text-anchor="middle" fill="' + LINE + '" stroke="none"';

  function msg(key) { return root.courseMessage(key, ""); }
  function pic(body) {
    return '<svg class="tn-pic" viewBox="0 0 110 100" fill="none" stroke="' + LINE + '" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + body + "</svg>";
  }
  /* Each sign says what the section is without its name. */
  var ART = {
    dict: pic('<path d="M4 24v66q28-10 51 4q23-14 51-4V24z" fill="#E04A40"/><path d="M55 22Q38 8 10 14v64q26-6 45 8z" fill="#fff"/><path d="M55 22Q72 8 100 14v64q-26-6-45 8z" fill="#FFF3DB"/><text x="33" y="58" font-size="32" ' + HANZI + '>字</text><path d="M66 32q12-6 24-5M66 45q8-4 14-4" stroke="#b9a68a"/><circle cx="83" cy="62" r="17" fill="#cfeaff"/><path d="M76 58q3-6 9-6" stroke="#fff"/><path d="M96 75l11 12" stroke-width="11"/><path d="M96 75l11 12" stroke="#FFC83D" stroke-width="5"/>'),
    test: pic('<rect x="14" y="5" width="66" height="90" rx="10" fill="#fff"/><rect x="26" y="14" width="42" height="19" rx="6" fill="#E04A40" stroke-width="3"/><text x="47" y="28.5" font-size="13" font-family="Arial,sans-serif" font-weight="800" text-anchor="middle" fill="#fff" stroke="none">HSK</text><path d="M25 48l5 5 8-10M25 66l5 5 8-10" stroke="#23935d" stroke-width="5"/><path d="M47 49h22M47 67h14M47 84h10" stroke="#c9b99b" stroke-width="4"/><rect x="26" y="79" width="10" height="10" rx="3" stroke="#c9b99b"/><g transform="rotate(32 84 58)"><path d="M76 24h16v46l-8 15-8-15z" fill="#fff"/><path d="M76 24h16v46H76z" fill="#2E86C1"/><path d="M76 24h16v-5a6 6 0 0 0-6-6h-4a6 6 0 0 0-6 6z" fill="#ff9c8f"/></g>'),
    recog: pic('<rect x="6" y="6" width="66" height="66" rx="13" fill="#fff"/><path d="M39 11v56M11 39h56" stroke="#f0a49b" stroke-width="2" stroke-dasharray="4 5"/><text x="39" y="56" font-size="46" ' + HANZI + '>火</text><rect x="54" y="42" width="50" height="52" rx="13" fill="#FFE3B3"/><path d="M80 48q2 10 9 16t6 15a15 15 0 0 1-31 1q0-8 6-13q2 5 5 5q4-9 5-24z" fill="#FF7A3D" stroke-width="3"/><path d="M80 72q7 6 5 12a6 6 0 0 1-11 0q0-6 6-12z" fill="#FFD23F" stroke="none"/>'),
    pron: pic('<rect x="39" y="5" width="32" height="54" rx="16" fill="#E04A40"/><path d="M39 26h11M39 38h11" stroke-width="3"/><path d="M28 42v4a27 27 0 0 0 54 0v-4M55 73v18M38 93h34" stroke="currentColor" stroke-width="5"/><path d="M16 26q-7 15 0 30M94 26q7 15 0 30" stroke="#d0670b" stroke-width="5"/>'),
    mist: pic('<rect x="8" y="6" width="70" height="78" rx="12" fill="#fff"/><path d="M26 24l28 28M54 24L26 52" stroke="#E04A40" stroke-width="9"/><path d="M24 69h20" stroke="#c9b99b" stroke-width="4"/><circle cx="78" cy="68" r="25" fill="#2FA06A"/><path d="M67 69l8 8 15-17" stroke="#fff" stroke-width="7"/>')
  };

  /* What waits today, from the learner's own records; nothing waiting shows nothing. */
  function count(field, key) {
    var n = Math.floor(Number(root.MAP && root.MAP.training && root.MAP.training[field]) || 0), form = "other";
    if (n < 1) return "";
    try { form = new Intl.PluralRules(root.LANG === "tj" ? "tg" : root.LANG).select(n); } catch (e) {}
    var text = msg("training." + key + "." + form) || msg("training." + key + ".other");
    return "<span>" + root.esc(text.replace("{n}", n > 99 ? "99+" : String(n))) + "</span>";
  }
  function card(id, cls, title, extra) {
    return '<button type="button" class="' + cls + " " + cls.slice(0, 2) + "-" + id + '" id="m-' + id + '" data-tool="' + id + '">' + (cls === "tn-row" ? ART[id] : "") + "<strong>" + root.esc(title) + "</strong>" + (cls === "tn-row" ? extra : ART[id]) + "</button>";
  }
  function head(title) { return '<div class="htop"><h1 class="section-title">' + root.esc(title) + "</h1></div>"; }
  function hub() {
    return head(msg("nav.training")) + '<div class="tn-hub">'
      + '<button type="button" class="tn-voice" id="m-voice" data-tool="voice"><strong>' + root.esc(msg("training.voice")) + '</strong><span class="tn-go"><i class="ti ti-phone" aria-hidden="true"></i>' + root.esc(msg("training.talk")) + '</span><span class="tn-orb" aria-hidden="true"><span class="v8-home-orb"></span></span></button>'
      + '<div class="tn-pair">' + card("dict", "tn-big", msg("training.dict"), "") + card("test", "tn-big", msg("training.test"), "") + "</div>"
      + '<div class="tn-rows">' + card("recog", "tn-row", msg("recog"), count("recognition", "words")) + card("pron", "tn-row", msg("training.pron"), count("pronunciation", "words")) + card("mist", "tn-row", msg("mistakes"), count("mistakes", "items")) + "</div></div>";
  }
  /* Lenta without a series for the learner, or with a module that did not load: said, with a way on.
     Before the account is known nothing is claimed yet. */
  function noSeries(failed) {
    if (!root.MAP) return head(msg("nav.stories")) + '<div class="tn-none"><p role="status">' + root.esc(root.commonMessage("state.loading", "")) + "</p></div>";
    return head(msg("nav.stories")) + '<div class="tn-none"><i class="tn-reel">' + root.hskTabs.svg(root.hskTabs.reel) + "</i><p>" + root.esc(msg(failed ? "stories.failed" : "stories.none")) + '</p><button type="button" data-tool="' + (failed ? "again" : "hub") + '">' + root.esc(msg(failed ? "courseLoadError.btn" : "nav.training")) + "</button></div>";
  }

  var TOOLS = { dict: "openDict", test: "openTest", recog: "openRecog", pron: "openPron", mist: "openMistakes" };
  function open(tool) {
    if (!root.MAP) return; // the first paint comes before the account is known
    if (tool === "hub") { root.App.show("voice"); return; }
    if (tool === "again") { root.trainingScreen("stories"); return; }
    if (tool === "voice") { root.App.openVoiceCall(); return; }
    /* HSK 3.0 without access closes the tools, not the tab. */
    if (TOOLS[tool] && root.practiceAllowed(function () { open(tool); })) root.App[TOOLS[tool]]();
  }
  function screen(tab, failed) {
    var box = root.document.getElementById("s-" + tab), html = tab === "stories" ? noSeries(failed) : hub();
    if (!box || drawn[tab] === html && box.querySelector(".tn-hub,.tn-none")) return; // the same page keeps its focus
    var held = box.contains(root.document.activeElement) && root.document.activeElement.id;
    drawn[tab] = html;
    box.innerHTML = html;
    if (held && root.document.getElementById(held)) root.document.getElementById(held).focus({ preventScroll: true });
    box.onclick = function (event) {
      var button = event.target.closest && event.target.closest("[data-tool]");
      if (button) open(button.dataset.tool);
    };
  }

  root.HskTraining = { screen: screen };
})(typeof window === "undefined" ? null : window);
