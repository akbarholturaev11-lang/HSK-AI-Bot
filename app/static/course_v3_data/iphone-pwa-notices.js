/* Existing iPhone PWA course enhancement: read-only inbox and latest rejected
   checkout action. Server remains the only account, payment and notice authority.
   No Telegram initData, synthetic rewards, push acknowledgments or local tokens. */
(function () {
  "use strict";
  if (location.pathname !== "/iphone-pwa/course") return;

  var overlay = document.createElement("div");
  overlay.id = "hsk-pwa-notice-root";
  overlay.hidden = true;
  overlay.innerHTML =
    '<div class="hsk-pwa-notice-scrim" data-pwa-close></div>' +
    '<section class="hsk-pwa-notice-card" role="dialog" aria-modal="true" aria-labelledby="hsk-pwa-notice-title" tabindex="-1">' +
      '<div class="hsk-pwa-notice-head"><h2 id="hsk-pwa-notice-title"></h2>' +
        '<button type="button" class="hsk-pwa-close" data-pwa-close aria-label="Close">×</button></div>' +
      '<div class="hsk-pwa-push-view" id="hsk-pwa-push-view" hidden>' +
        '<p id="hsk-pwa-push-status" role="status" aria-live="polite"></p>' +
        '<p id="hsk-pwa-push-body"></p>' +
        '<button type="button" id="hsk-pwa-push-action"></button></div>' +
      '<div class="hsk-pwa-notice-list" id="hsk-pwa-notice-list" role="region" aria-labelledby="hsk-pwa-notice-title" tabindex="0"></div>' +
      '<div class="hsk-pwa-notice-urgent" hidden>' +
        '<button type="button" class="hsk-pwa-urgent-close" data-pwa-close aria-label="Close">×</button>' +
        '<div class="hsk-pwa-notice-icon" aria-hidden="true">' +
          '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>' +
        '</div>' +
        '<h2 id="hsk-pwa-urgent-title"></h2>' +
        '<p id="hsk-pwa-urgent-body"></p><small id="hsk-pwa-urgent-meta"></small>' +
        '<div class="hsk-pwa-notice-urgent-actions">' +
          '<button type="button" class="hsk-pwa-notice-primary" data-pwa-retry></button>' +
        '</div>' +
      '</div>' +
    '</section>';
  document.body.appendChild(overlay);
  overlay.querySelector(".hsk-pwa-close").setAttribute(
    "aria-label", commonMessage("action.close", "Close")
  );

  var panel = overlay.querySelector('[role="dialog"]');
  var list = overlay.querySelector("#hsk-pwa-notice-list");
  var heading = overlay.querySelector("#hsk-pwa-notice-title");
  var urgent = overlay.querySelector(".hsk-pwa-notice-urgent");
  var pushControl = overlay.querySelector("#hsk-pwa-push-view");
  var pushStatus = overlay.querySelector("#hsk-pwa-push-status");
  var pushBody = overlay.querySelector("#hsk-pwa-push-body");
  var pushButton = overlay.querySelector("#hsk-pwa-push-action");
  var activeMode = null;
  var owner = null;
  var latestData = null;
  var lastFocus = null;
  var inMemoryDismissals = new Set();
  var fetchInFlight = {};
  var urgentPending = null;
  var interruptRetries = 0;
  var checkGeneration = 0;
  // Inbox list state for this open: whether settled content has been shown,
  // and whether the last paint was the pending (placeholder) state.
  var inboxShown = false;
  var inboxBusy = false;
  var lastResumeCheck = 0;
  var displayedPaymentId = null;
  var pushState = null;
  var pushBusy = false;
  // Never show unknown or previous-session push preferences while verifying.
  var pushStatusPending = false;
  var pushStatusFailed = false;
  var pushRegistrationPromise = null;

  // These strings are already authored in the shared UZ/RU/TJ catalogs.
  // Do not create a second per-page translation dictionary.
  function courseLabel(key) { return courseMessage(key, ""); }
  function commonLabel(key) { return commonMessage(key, ""); }
  function labels() {
    return {
      title: commonLabel("desktopA11y.notifications"),
      back: commonLabel("action.back"),
      close: courseLabel("subscriptionPage.close") || commonLabel("action.close"),
      error: courseLabel("subscriptionPage.error"),
      retryLoad: courseLabel("courseLoadError.btn"),
      empty: courseLabel("pwaInbox.empty"),
      rejected: courseLabel("subscriptionPage.proRejectedTitle"),
      hsk30Rejected: courseLabel("subscriptionPage.paymentRejectedTitle"),
      approved: courseLabel("subscriptionPage.proApprovedTitle"),
      hsk30Approved: courseLabel("subscriptionPage.paymentApprovedTitle"),
      retry: courseLabel("subscriptionPage.retryPayment"),
      rejectedText: courseLabel("subscriptionPage.paymentRejectedText"),
      proApprovedText: courseLabel("subscriptionPage.proApprovedText"),
      hsk30ApprovedText: courseLabel("subscriptionPage.paymentApprovedText"),
      planTen: courseLabel("subscriptionNested.planLabels.ten"),
      planMonth: courseLabel("subscriptionNested.planLabels.month"),
      planQuarter: courseLabel("subscriptionNested.planLabels.quarter"),
      methodAlipay: courseLabel("subscriptionNested.methods.alipay.title"),
      methodWechat: courseLabel("subscriptionNested.methods.wechat.title"),
      pushEnable: courseLabel("pwaPush.enable"),
      pushDisable: courseLabel("pwaPush.disable"),
      pushTitle: courseLabel("pwaPush.title"),
      pushBody: courseLabel("pwaPush.promptBody"),
      pushOff: courseLabel("pwaPush.off"),
      pushInstallRequired: courseLabel("pwaPush.installRequired"),
      pushEnabled: courseLabel("pwaPush.enabled"),
      pushBlocked: courseLabel("pwaPush.blocked"),
      pushError: courseLabel("pwaPush.error"),
      // Push status is not a payment: never reuse checkout "Calculating..."
      // or "Resend payment" copy for the Push settings action slot.
      pushLoading: commonLabel("state.loading"),
      pushRetry: courseLabel("practiceGate.retry")
    };
  }
  function actorId(data) {
    var id = Number(data && data.user_id);
    return Number.isSafeInteger(id) && id > 0 ? id : null;
  }
  function dismissedKey(paymentId) {
    return "hskai:pwa:rejected:" + owner + ":" + paymentId;
  }
  function wasDismissed(paymentId) {
    var key = dismissedKey(paymentId);
    if (inMemoryDismissals.has(key)) return true;
    try { return localStorage.getItem(key) === "1"; } catch (_) { return false; }
  }
  function rejectedTitle(payment) {
    var t = labels();
    return payment && payment.plan_type === "hsk30_unlock" ? t.hsk30Rejected : t.rejected;
  }
  function formatStamp(iso) {
    var date = new Date(iso);
    if (!iso || isNaN(date.getTime())) return "";
    try {
      return new Intl.DateTimeFormat({uz:"uz-UZ", ru:"ru-RU", tj:"tg-TJ"}[LANG] || "ru-RU",
        {day:"numeric", month:"short", year:"numeric", hour:"2-digit", minute:"2-digit"}).format(date);
    } catch (_) { return date.toLocaleString(); }
  }
  // Receipt summary from the server's read-only projection: plan, amount,
  // method, receipt number and review time. No admin free text.
  function paymentMeta(p) {
    if (!p) return "";
    var t = labels();
    var plan = {"10_days":t.planTen, "1_month":t.planMonth, "3_months":t.planQuarter}[p.plan_type] || "";
    var amount = p.amount && p.currency ? String(p.amount) + " " + String(p.currency) : "";
    var method = {alipay:t.methodAlipay, wechat:t.methodWechat}[p.payment_method] || "";
    var id = Number(p.payment_id) > 0 ? "\u2116" + Number(p.payment_id) : "";
    return [plan, amount, method, id, formatStamp(p.reviewed_at)].filter(Boolean).join(" \u00b7 ");
  }
  function paymentBody(p) {
    var t = labels(), hsk30 = p && p.plan_type === "hsk30_unlock";
    if (!p) return "";
    if (p.status === "approved") return hsk30 ? t.hsk30ApprovedText : t.proApprovedText;
    return [p.reason, t.rejectedText].filter(Boolean).join("\n");
  }
  function openCheckout(pay) {
    // step=pay resumes at the receipt upload instead of the country step.
    var url = "/iphone-pwa/checkout?lang=" + encodeURIComponent(LANG) + "&step=pay";
    if (pay && ["visa", "alipay", "wechat"].includes(pay.payment_method))
      url += "&method=" + encodeURIComponent(pay.payment_method);
    if (pay && pay.payment_method === "visa" && ["tj", "uz", "ru", "other"].includes(pay.card_country))
      url += "&country=" + encodeURIComponent(pay.card_country);
    if (pay && pay.plan_type === "hsk30_unlock") url += "&mode=hsk30_unlock&plan=hsk30_unlock";
    else if (pay && ["10_days","1_month","3_months"].includes(pay.plan_type))
      url += "&plan=" + encodeURIComponent(pay.plan_type);
    close();
    if (window.App && typeof App.openPwaCheckout === "function") {
      App.openPwaCheckout(new URL(url, location.href).searchParams);
    } else {
      location.assign(url);
    }
  }
  function markDismissed() {
    // Freeze the exact receipt the user actually saw. An async refresh may
    // replace latestData with a newer receipt while this dialog remains open.
    if (activeMode !== "urgent" || !displayedPaymentId || !owner) return;
    var key = dismissedKey(displayedPaymentId);
    inMemoryDismissals.add(key);
    try { localStorage.setItem(key, "1"); } catch (_) { /* Safari private mode */ }
  }

  function close() {
    if (overlay.hidden) return;
    markDismissed();
    ++checkGeneration;
    overlay.hidden = true;
    activeMode = null;
    displayedPaymentId = null;
    if (lastFocus && lastFocus.isConnected && typeof lastFocus.focus === "function") lastFocus.focus({preventScroll:true});
    if (window.NavBack) window.NavBack.sync();
  }
  function openMode(mode) {
    if (overlay.hidden) lastFocus = document.activeElement;
    activeMode = mode;
    displayedPaymentId = mode === "urgent" && latestData && latestData.account &&
      latestData.account.payment_action
      ? latestData.account.payment_action.payment_id : null;
    overlay.hidden = false;
    var t = labels();
    var isUrgent = mode === "urgent";
    var isPush = mode === "push";
    overlay.className = isUrgent ? "" : "is-page";
    panel.setAttribute("aria-labelledby", isUrgent ? "hsk-pwa-urgent-title" : "hsk-pwa-notice-title");
    overlay.querySelector(".hsk-pwa-notice-head").hidden = isUrgent;
    list.hidden = isUrgent || isPush;
    pushControl.hidden = !isPush;
    urgent.hidden = !isUrgent;
    if (isUrgent) {
      var urgentPay = latestData && latestData.account && latestData.account.payment_action;
      overlay.querySelector("#hsk-pwa-urgent-title").textContent = rejectedTitle(urgentPay);
      overlay.querySelector("#hsk-pwa-urgent-body").textContent = urgentPay && urgentPay.reason || "";
      overlay.querySelector("#hsk-pwa-urgent-meta").textContent = paymentMeta(urgentPay);
      overlay.querySelector("[data-pwa-retry]").textContent = t.retry;
      urgent.querySelector("[data-pwa-close]").setAttribute("aria-label", t.close);
    } else {
      heading.textContent = isPush ? t.pushTitle : t.title;
      var back = overlay.querySelector(".hsk-pwa-close");
      back.setAttribute("aria-label", t.back);
      back.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m15 18-6-6 6-6"/></svg>';
    }
    panel.focus({preventScroll:true});
    if (window.NavBack) window.NavBack.sync();
  }
  function putMessage(title, body, action, paymentStatus, payment, meta, cta) {
    var isAction = action === "course" || action === "subscription" ||
      action === "rating" || action === "profile" || action === "friends" || action === "quests";
    var row = document.createElement(isAction ? "button" : "div");
    row.className = "hsk-pwa-notice-row";
    if (paymentStatus === "approved" || paymentStatus === "rejected") {
      row.className += " is-" + paymentStatus;
      row.setAttribute("data-payment-status", paymentStatus);
    }
    if (isAction) {
      row.type = "button";
      row.addEventListener("click", function () { navigate(action, payment); });
    }
    var strong = document.createElement("strong");
    strong.textContent = String(title || "").slice(0, 160);
    row.appendChild(strong);
    if (body && body !== title) {
      var small = document.createElement("small");
      small.textContent = String(body).slice(0, 420);
      row.appendChild(small);
    }
    if (meta) {
      var metaNode = document.createElement("small");
      metaNode.className = "hsk-pwa-notice-meta";
      metaNode.textContent = String(meta).slice(0, 200);
      row.appendChild(metaNode);
    }
    if (cta && isAction) {
      var ctaNode = document.createElement("span");
      ctaNode.className = "hsk-pwa-notice-cta";
      ctaNode.textContent = cta;
      row.appendChild(ctaNode);
    }
    list.appendChild(row);
  }
  function navigate(action, payment) {
    if (action === "subscription") {
      openCheckout(payment);
    } else if (action === "friends") {
      close();
      if (window.App && typeof App.openFriends === "function") App.openFriends();
    } else if (action === "quests") {
      close();
      if (typeof window.openQuests === "function") window.openQuests(true);
    } else if (action === "rating" || action === "profile" || action === "course") {
      close();
      if (window.App && typeof App.show === "function") App.show(action);
    }
  }
  function render() {
    var t = labels();
    if (activeMode === "push") {
      heading.textContent = t.pushTitle;
      pushBody.textContent = t.pushBody;
      paintPushControl();
      return;
    }
    if (activeMode !== "inbox") return;
    var scrollTop = list.scrollTop;
    list.replaceChildren();
    var course = latestData.course || {};
    var account = latestData.account || {};
    var rows = [];
    [course.notifications, account.notices].forEach(function (items) {
      (Array.isArray(items) ? items : []).slice(0, 20).forEach(function (item) {
        if (item && typeof item === "object") rows.push(item);
      });
    });
    var reviews = Array.isArray(account.payment_reviews) ? account.payment_reviews : [];
    var activePayment = account.payment_action;
    reviews.slice(0, 10).forEach(function (review) {
      if (!review || !["approved", "rejected"].includes(review.status)) return;
      var hsk30 = review.plan_type === "hsk30_unlock";
      var title = review.status === "rejected"
        ? (hsk30 ? t.hsk30Rejected : t.rejected)
        : (hsk30 ? t.hsk30Approved : t.approved);
      var retry = activePayment && activePayment.status === "rejected" &&
        Number(review.payment_id) === Number(activePayment.payment_id) ? activePayment : null;
      rows.push({title:title, action:retry ? "subscription" : review.status === "approved" ? "course" : "",
        payment:retry, body:paymentBody(review), meta:paymentMeta(review), cta:retry ? t.retry : "",
        paymentStatus:review.status, created_at:review.reviewed_at});
    });
    if (activePayment && activePayment.status === "rejected" &&
        !reviews.some(function (review) { return Number(review.payment_id) === Number(activePayment.payment_id); })) {
      rows.push({title:rejectedTitle(activePayment), action:"subscription",
        payment:activePayment, body:paymentBody(activePayment), meta:paymentMeta(activePayment), cta:t.retry,
        paymentStatus:"rejected", created_at:activePayment.reviewed_at});
    }
    var pending = latestData.course === undefined || latestData.account === undefined;
    // First paint of an open: notice-shaped rows until both feeds settle, so
    // the merged, date-sorted list is drawn once and never re-sorts in view.
    if (pending && !inboxShown) {
      putPlaceholders(3);
    } else {
      rows.sort(function (a, b) {
        return (Date.parse(b.created_at) || 0) - (Date.parse(a.created_at) || 0);
      }).forEach(function (row) {
        // The stored action is "rating", which apps without Friends open.
        var friends = row.key === "friend_request" || row.key === "friend_accepted";
        var quests = /^friend_(quest|nudge)/.test(row.key || "");
        putMessage(row.title, row.body, friends ? "friends" : quests ? "quests" : row.action, row.paymentStatus, row.payment, row.meta, row.cta);
      });
      if (pending) {
        // A retry keeps what is already shown; the retried feed gets a row below.
        putPlaceholders(list.children.length ? 1 : 3);
      } else if (latestData.course === null || latestData.account === null) {
        putFeedError(t);
      } else if (!list.children.length) {
        var empty = document.createElement("p");
        empty.className = "hsk-pwa-notice-empty";
        empty.setAttribute("role", "status");
        empty.textContent = t.empty;
        list.appendChild(empty);
      }
    }
    if (!pending) {
      if (inboxBusy) {
        Array.prototype.forEach.call(list.children, function (node) { node.className += " is-fresh"; });
      }
      inboxShown = true;
    }
    inboxBusy = pending;
    list.setAttribute("aria-busy", String(pending));
    list.scrollTop = scrollTop || 0;
  }
  function putPlaceholders(count) {
    for (var i = 0; i < count; i++) {
      var row = document.createElement("div");
      row.className = "hsk-pwa-notice-row is-skeleton";
      row.setAttribute("aria-hidden", "true");
      for (var line = 0; line < 3; line++) {
        var ink = document.createElement("span");
        ink.className = "pwa-layout-ink";
        row.appendChild(ink);
      }
      list.appendChild(row);
    }
  }
  function putFeedError(t) {
    var box = document.createElement("div");
    box.className = "hsk-pwa-notice-error";
    var text = document.createElement("p");
    text.className = "hsk-pwa-notice-empty";
    text.setAttribute("role", "status");
    text.textContent = t.error;
    box.appendChild(text);
    var retry = document.createElement("button");
    retry.type = "button";
    retry.className = "hsk-pwa-notice-secondary hsk-pwa-notice-retry";
    retry.setAttribute("data-pwa-feed-retry", "");
    retry.textContent = t.retryLoad;
    box.appendChild(retry);
    list.appendChild(box);
  }
  function fetchFeed(kind) {
    if (fetchInFlight[kind]) return fetchInFlight[kind];
    fetchInFlight[kind] = (async function () {
      var options = {credentials:"same-origin",cache:"no-store",redirect:"error"};
      if (typeof AbortSignal !== "undefined" && typeof AbortSignal.timeout === "function")
        options.signal = AbortSignal.timeout(6000);
      var actor = await pwaCourseActor();
      var verifiedOwner = actorId(actor);
      if (!verifiedOwner) throw new Error("pwa_owner_unavailable");
      if (owner && owner !== verifiedOwner) {
        close(); location.replace("/iphone-pwa"); throw new Error("pwa_actor_changed");
      }
      owner = verifiedOwner;
      var response = await fetch("/api/v3/pwa/" +
        (kind === "course" ? "notifications" : "account-notices"), options);
      if (!response.ok) throw new Error("pwa_notice_unavailable");
      var content = await response.json();
      if (!content || content.ok !== true) throw new Error("pwa_notice_invalid");
      // Revalidate the cookie after the feed returns. A slow feed cannot hold
      // up a second feed that already has a verified owner and response.
      var result = await fetch("/api/v3/pwa-auth/session", options);
      if (!result.ok && result.status !== 401 && result.status !== 403)
        throw new Error("pwa_session_unavailable");
      if (!result.ok || actorId(await result.json()) !== verifiedOwner) {
        latestData = null;
        close(); location.replace("/iphone-pwa"); throw new Error("pwa_actor_changed");
      }
      return content;
    }()).finally(function () { delete fetchInFlight[kind]; });
    return fetchInFlight[kind];
  }
  function isStandalonePwa() {
    return !!(window.navigator && window.navigator.standalone === true) ||
      !!(window.matchMedia && window.matchMedia("(display-mode: standalone)").matches);
  }
  function isAppleStandalonePwa() {
    // This sender is configured only for Apple's Web Push endpoint. Avoid
    // showing a broken opt-in on an installed Android/Chrome PWA.
    return isStandalonePwa() && !!window.navigator &&
      window.navigator.vendor === "Apple Computer, Inc.";
  }
  function pushSupported() {
    return !!(isAppleStandalonePwa() && window.isSecureContext &&
      window.navigator && "serviceWorker" in window.navigator &&
      window.PushManager && window.Notification);
  }
  function updateSettingsPushStatus() {
    var node = document.getElementById("pwa-push-settings-status");
    if (!node) return;
    var t = labels();
    // The row shows a short state. Install instructions stay in the push view.
    var value = pushStatusPending && pushSupported() ? t.pushLoading
      : !pushSupported() ? t.pushOff
      : !pushState || !pushState.enabled ? t.pushOff
        : Notification.permission === "denied" ? t.pushBlocked
          : pushOn() ? t.pushEnabled : t.pushOff;
    node.textContent = value;
  }
  // On only while this phone really shows them: the server keeps a phone whose
  // notifications were switched off in iOS settings.
  function pushOn() {
    return !!(pushState && pushState.subscribed) && pushSupported() && Notification.permission === "granted";
  }
  function pushChanged(failed) {
    try { window.dispatchEvent(new CustomEvent("hsk-pwa-push-changed", {detail:{failed:failed}})); } catch (_) {}
  }
  function paintPushControl() {
    var t = labels();
    var supported = pushSupported();
    var enabled = !!(pushState && pushState.enabled);
    var denied = supported && Notification.permission === "denied";
    var subscribed = pushOn();
    var waiting = pushStatusPending && supported;
    var retry = pushStatusFailed && supported && !waiting;
    pushControl.hidden = activeMode !== "push";
    pushStatus.textContent = !supported ? t.pushInstallRequired
      : waiting ? t.pushLoading : retry ? t.pushError
        : !enabled ? t.pushOff : denied && !subscribed ? t.pushBlocked
          : subscribed ? t.pushEnabled : "";
    // Keep a fixed action slot through pending/error/ready without allowing
    // writes until the current cookie owner and Push state are confirmed.
    pushButton.hidden = !supported || (!waiting && !retry && (!enabled || (denied && !subscribed)));
    pushButton.disabled = pushBusy || waiting;
    pushButton.textContent = waiting ? t.pushLoading : retry ? t.pushRetry
      : subscribed ? t.pushDisable : t.pushEnable;
    updateSettingsPushStatus();
  }
  async function preparePushRegistration() {
    if (!pushRegistrationPromise) {
      pushRegistrationPromise = (async function () {
        var registration = await navigator.serviceWorker.getRegistration("/iphone-pwa/");
        if (!registration) registration = await navigator.serviceWorker.register(
          "/iphone-pwa/sw.js", {scope:"/iphone-pwa/"}
        );
        await navigator.serviceWorker.ready;
        return registration;
      }()).catch(function (error) {
        pushRegistrationPromise = null;
        throw error;
      });
    }
    return pushRegistrationPromise;
  }
  async function refreshPushStatus() {
    if (!pushSupported()) {
      pushState = {enabled:false,subscribed:false,unsupported:true};
      paintPushControl();
      return;
    }
    var actor = await pwaCourseActor();
    var verifiedOwner = actorId(actor);
    if (!verifiedOwner || (owner && owner !== verifiedOwner)) {
      close(); location.replace("/iphone-pwa"); throw new Error("pwa_actor_changed");
    }
    owner = verifiedOwner;
    var response = await fetch("/api/v3/pwa/push/status", {
      credentials: "same-origin", cache: "no-store", redirect: "error"
    });
    var data = await response.json();
    if (!response.ok || !data || data.ok !== true || verifiedOwner !== actorId(data)) {
      throw new Error("pwa_push_status_unavailable");
    }
    // An account can change while the status GET is in flight. As with the
    // Inbox feeds, never render that old account's Push configuration.
    var sessionResponse = await fetch("/api/v3/pwa-auth/session", {
      credentials:"same-origin", cache:"no-store", redirect:"error"
    });
    if (!sessionResponse.ok || actorId(await sessionResponse.json()) !== verifiedOwner) {
      pushState = null;
      close();
      location.replace("/iphone-pwa");
      throw new Error("pwa_actor_changed");
    }
    pushState = data;
    paintPushControl();
    if (data.enabled && !data.subscribed && Notification.permission !== "denied")
      preparePushRegistration().catch(function () {});
  }
  function base64UrlBytes(value) {
    var padded = String(value || "").replace(/-/g, "+").replace(/_/g, "/");
    while (padded.length % 4) padded += "=";
    var raw = atob(padded), bytes = new Uint8Array(raw.length);
    for (var i = 0; i < raw.length; i += 1) bytes[i] = raw.charCodeAt(i);
    return bytes;
  }
  async function pushRequest(url, method, body, actor) {
    var response = await fetch(url, {
      method: method, credentials: "same-origin", cache: "no-store", redirect: "error",
      headers: {"Content-Type": "application/json", "X-HSK-PWA-CSRF": actor.csrf},
      body: JSON.stringify(body || {})
    });
    var data = await response.json().catch(function () { return null; });
    if (!response.ok || !data || data.ok !== true) throw new Error("pwa_push_change_rejected");
    return data;
  }
  // A phone that refused before says "default" again after every start of the
  // app, and then refuses at once without opening its window. No person answers
  // a window that fast, so the caller can show the way to iOS settings instead.
  var NO_WINDOW_MS = 700, refusedUnseen = false;
  async function changePushSubscription() {
    refusedUnseen = false;
    if (pushBusy || !pushState) return;
    var askedAt = Date.now();
    // The learner decides here and now, so an older wait for iOS settings
    // (iphone-pwa-optin.js) must not switch this phone on again later.
    try { window.localStorage.removeItem("hsk_pwa_optin_wait"); } catch (_) {}
    // iOS Safari requires the permission request to start in the trusted
    // button gesture; do this before any network/session await.
    // What the switch shows is what the tap turns round.
    var wasOn = pushOn();
    var permissionPromise = !wasOn && Notification.permission === "default"
      ? Notification.requestPermission().then(function (answer) {
          refusedUnseen = answer === "denied" && Date.now() - askedAt < NO_WINDOW_MS;
          return answer;
        })
      : Promise.resolve(Notification.permission);
    pushBusy = true;
    paintPushControl();
    var failed = false;
    try {
      var actor = await pwaCourseActor();
      if (actorId(actor) !== owner) throw new Error("pwa_actor_changed");
      if (wasOn) {
        await pushRequest("/api/v3/pwa/push/revoke", "POST",
          {subscription_id: pushState.subscription_id}, actor);
        var currentRegistration = await navigator.serviceWorker.getRegistration("/iphone-pwa/");
        if (currentRegistration && currentRegistration.pushManager) {
          var currentSubscription = await currentRegistration.pushManager.getSubscription();
          if (currentSubscription) {
            try { await currentSubscription.unsubscribe(); }
            catch (_) { /* Server revocation is authoritative if local cleanup fails. */ }
          }
        }
      } else {
        var permission = await permissionPromise;
        if (permission !== "granted") {
          paintPushControl();
          return;
        }
        var registration = await preparePushRegistration();
        var subscription = await registration.pushManager.getSubscription();
        if (!subscription) {
          subscription = await registration.pushManager.subscribe({
            userVisibleOnly: true,
            applicationServerKey: base64UrlBytes(pushState.public_key)
          });
        }
        // PushSubscription.toJSON() includes expirationTime on Safari. The
        // strict API owns only endpoint + two public subscription keys;
        // sending the extra field causes a deterministic HTTP 422.
        var raw = subscription.toJSON(), keys = raw && raw.keys;
        if (!raw || !keys) throw new Error("pwa_push_subscription_invalid");
        await pushRequest("/api/v3/pwa/push/subscribe", "POST", {
          endpoint:raw.endpoint, keys:{p256dh:keys.p256dh,auth:keys.auth}
        }, actor);
      }
      await refreshPushStatus();
    } catch (_) {
      failed = true;
    } finally {
      pushBusy = false;
      pushChanged(failed);
      if (activeMode === "push") {
        render();
        if (failed) pushStatus.textContent = labels().pushError;
      } else {
        updateSettingsPushStatus();
      }
    }
  }
  async function openPushSettings() {
    urgentPending = null;
    ++checkGeneration;
    // No transient "Off" or old user's subscription while cookie proof is pending.
    pushState = null;
    pushStatusFailed = false;
    pushStatusPending = true;
    openMode("push");
    render();
    var failed = false;
    try { await refreshPushStatus(); }
    catch (_) { failed = true; }
    finally {
      pushStatusPending = false;
      pushStatusFailed = failed;
      if (activeMode === "push") paintPushControl();
    }
  }
  function clearAppBadge() {
    try { if (navigator.clearAppBadge) navigator.clearAppBadge().catch(function () {}); } catch (_) {}
    try { if (window.caches) caches.delete("hsk-pwa-badge-v1").catch(function () {}); } catch (_) {}
  }
  async function open(fromPush) {
    urgentPending = null;
    clearAppBadge();
    var check = ++checkGeneration;
    latestData = {};
    inboxShown = false;
    inboxBusy = false;
    openMode("inbox");
    render();
    await loadFeeds(["course", "account"], check, fromPush);
  }
  function loadFeeds(kinds, check, fromPush) {
    return Promise.all(kinds.map(async function (kind) {
      var result = await fetchFeed(kind).catch(function () { return null; });
      if (check !== checkGeneration) return;
      latestData[kind] = result;
      if (activeMode === "inbox") render();
      var action = kind === "account" && result && result.payment_action;
      if (fromPush && activeMode === "inbox" && action && action.status === "rejected" &&
          owner && !wasDismissed(action.payment_id)) openMode("urgent");
    }));
  }
  // In-place retry of the feeds that failed in this open. It keeps the open's
  // check, so closing the inbox still drops late results; fetchFeed keeps
  // every owner check. A retry is browsing, so it never raises the payment dialog.
  function retryFeeds() {
    if (activeMode !== "inbox" || !latestData) return Promise.resolve();
    var kinds = ["course", "account"].filter(function (kind) { return latestData[kind] === null; });
    if (!kinds.length) return Promise.resolve();
    kinds.forEach(function (kind) { latestData[kind] = undefined; });
    var focused = document.activeElement;
    var refocus = !!(focused && typeof focused.hasAttribute === "function" &&
      focused.hasAttribute("data-pwa-feed-retry"));
    render();
    // The retry button is replaced; keep keyboard focus inside the inbox.
    if (refocus) list.focus({preventScroll:true});
    return loadFeeds(kinds, checkGeneration, false);
  }
  function canInterrupt() {
    if (document.visibilityState === "hidden" || !overlay.hidden) return false;
    // Never obscure lessons, other sheets, onboarding or browser restores.
    if (document.querySelector("#flow.on,#sheet.on,#paywall.on,#secov.on,#resourceov.on,#tour.on,#upov.on,#writeov.on,#levelup.on,#s-settings.on,#pwa-checkout-layer,#pwa-practice-layer:not([hidden]),#hsk-pwa-feedback-root:not([hidden]),#hsk-optin,html.qs-open")) return false;
    // A payment alert must never steal the iOS keyboard or a learner's input focus.
    if (document.activeElement && typeof document.activeElement.matches === "function" &&
        document.activeElement.matches('input,textarea,select,[contenteditable="true"]')) return false;
    var splash = document.getElementById("hsk-launch-splash");
    if (splash && !splash.classList.contains("is-done")) return false;
    return true;
  }
  function presentPendingRejection() {
    var action = urgentPending;
    if (!action || !owner || wasDismissed(action.payment_id)) {
      urgentPending = null;
      return;
    }
    if (canInterrupt()) {
      urgentPending = null;
      openMode("urgent");
      return;
    }
    // Splash may outlast the initial delay on slower iPhones. Retry only
    // the visual check: never refetch data, poll a provider or interrupt a
    // lesson. The inbox remains accessible even if this window is missed.
    if (interruptRetries++ < 12) {
      window.setTimeout(presentPendingRejection, 1200);
    } else {
      urgentPending = null;
    }
  }
  async function offerLatestRejection() {
    // Browsing notices is an intentional user action, never interrupt it or
    // queue a surprise payment modal when the learner closes this inbox.
    if (document.visibilityState === "hidden" || activeMode === "inbox" || activeMode === "push" ||
        document.querySelector("#hsk-pwa-feedback-root:not([hidden])")) return;
    var check = ++checkGeneration;
    urgentPending = null;
    interruptRetries = 0;
    try {
      var account = await fetchFeed("account");
      if (check !== checkGeneration) return;
      latestData = {account:account};
      var action = account.payment_action;
      // If a newer pending/approved receipt supersedes the reviewed rejection,
      // do not leave a stale payment dialog on screen after Safari resumes.
      if (activeMode === "urgent" && (!action || action.payment_id !== displayedPaymentId ||
          action.status !== "rejected")) {
        close();
      }
      if (activeMode === "urgent" && action &&
          action.status === "rejected" && action.payment_id === displayedPaymentId) return;
      if (action && action.status === "rejected" && owner &&
          !wasDismissed(action.payment_id)) {
        urgentPending = action;
        presentPendingRejection();
      }
    } catch (_) { /* Read failure must not block course. */ }
  }
  function scheduleRecheck(force) {
    if (document.visibilityState === "hidden") return Promise.resolve();
    var now = Date.now();
    if (!force && now - lastResumeCheck < 3000) return Promise.resolve();
    lastResumeCheck = now;
    return offerLatestRejection();
  }
  overlay.addEventListener("click", function (ev) {
    if (ev.target.closest("[data-pwa-close]")) close();
    if (ev.target.closest("#hsk-pwa-push-action")) {
      if (pushStatusFailed) openPushSettings(); else changePushSubscription();
    }
    if (ev.target.closest("[data-pwa-retry]")) {
      openCheckout(latestData && latestData.account && latestData.account.payment_action);
    }
    if (ev.target.closest("[data-pwa-feed-retry]")) retryFeeds();
  });
  document.addEventListener("keydown", function (ev) {
    if (overlay.hidden) return;
    if (ev.key === "Escape") { ev.preventDefault(); close(); return; }
    if (ev.key !== "Tab") return;
    var buttons = Array.from(panel.querySelectorAll("button:not([hidden]):not(:disabled)"))
      .filter(function (button) { return button.offsetParent !== null && button.tabIndex >= 0; });
    if (!buttons.length) { ev.preventDefault(); panel.focus(); return; }
    var first = buttons[0], last = buttons[buttons.length - 1];
    if (ev.shiftKey && (document.activeElement === first || document.activeElement === panel)) {
      ev.preventDefault(); last.focus();
    } else if (!ev.shiftKey && document.activeElement === last) {
      ev.preventDefault(); first.focus();
    }
  });
  // Ask for notification permission once per device on the first tap after the
  // app opens. iOS only shows the system prompt from a trusted gesture, so the
  // request cannot run on load. Later changes stay in Settings.
  var AUTO_PUSH_KEY = "hsk_pwa_push_asked_v1";
  function autoPushAsked() {
    try { return window.localStorage.getItem(AUTO_PUSH_KEY) === "1"; }
    catch (_) { return true; }
  }
  function armAutoPushPrompt() {
    // With an `optin` block the server says when to ask, and iphone-pwa-optin.js
    // asks from its own button. The system window never opens on a stray tap.
    if (autoPushAsked() || !pushSupported() || Notification.permission !== "default") return;
    refreshPushStatus().then(function () {
      if (!pushState || !pushState.enabled || pushState.subscribed) return;
      function onGesture() {
        if (!window.MAP) return; // the map says which way of asking is open
        document.removeEventListener("pointerup", onGesture, true);
        if (window.MAP.optin) return;
        if (autoPushAsked() || Notification.permission !== "default") return;
        if (!pushState || !pushState.enabled || pushState.subscribed) return;
        try { window.localStorage.setItem(AUTO_PUSH_KEY, "1"); } catch (_) { return; }
        changePushSubscription();
      }
      document.addEventListener("pointerup", onGesture, true);
    }).catch(function () {});
  }
  window.addEventListener("load", function () {
    window.setTimeout(armAutoPushPrompt, 2500);
  }, {once:true});
  // Back from iOS settings, where the permission may have changed.
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState !== "visible" || !pushState || pushBusy) return;
    paintPushControl();
    pushChanged(false);
  });
  window.HskPwaInbox = {open:open,close:close,openPushSettings:openPushSettings,
    back:close,backTarget:function () { return overlay.hidden ? null : panel; },
    refreshPushStatus:refreshPushStatus,updateSettingsPushStatus:updateSettingsPushStatus,
    // Settings sheet: read-only state + the same gesture-safe subscribe/revoke path.
    pushInfo:function () {
      var supported = !!pushSupported();
      return {supported:supported, enabled:!!(pushState && pushState.enabled),
        subscribed:pushOn(), busy:pushBusy,
        denied:supported && Notification.permission === "denied",
        // The last request was refused by the phone itself, with no window.
        refusedUnseen:refusedUnseen};
    },
    togglePush:function () { return changePushSubscription(); }};
  // Only the latest actionable rejected receipt may interrupt, once per
  // verified owner + payment. Ordinary/new-content notices never pop up.
  window.addEventListener("load", function () {
    var pushRoute = false;
    try {
      var pushUrl = new URL(location.href);
      pushRoute = pushUrl.searchParams.get("notice") === "1";
      if (pushRoute) {
        pushUrl.searchParams.delete("notice");
        history.replaceState(history.state, "", pushUrl.pathname + pushUrl.search + pushUrl.hash);
      }
    } catch (_) { /* Keep normal course startup on malformed legacy URLs. */ }
    window.setTimeout(function () {
      // Browsers ignore the callback result, while deterministic harnesses
      // can await the scheduled refresh instead of racing its network reads.
      if (pushRoute) return open(true);
      return scheduleRecheck(true);
    }, 1900);
  }, {once:true});
  // Installed iOS Home Screen apps and Safari may resume from BFCache without
  // a new load event. Always re-read the latest *server-owned* payment action.
  window.addEventListener("pageshow", function (ev) {
    if (ev.persisted) return scheduleRecheck(true);
  });
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "visible") return scheduleRecheck(false);
  });

  var confirmRoot = document.createElement("div");
  confirmRoot.id = "hsk-pwa-confirm-root";
  confirmRoot.hidden = true;
  confirmRoot.innerHTML =
    '<div class="hsk-pwa-confirm-scrim" data-pwa-confirm-cancel></div>' +
    '<section class="hsk-pwa-confirm-card" role="dialog" aria-modal="true" aria-labelledby="hsk-pwa-confirm-title" tabindex="-1">' +
      '<div class="hsk-pwa-confirm-icon" aria-hidden="true">' +
        '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>' +
      '</div>' +
      '<h2 class="hsk-pwa-confirm-title" id="hsk-pwa-confirm-title"></h2>' +
      '<p class="hsk-pwa-confirm-body" id="hsk-pwa-confirm-body"></p>' +
      '<div class="hsk-pwa-confirm-actions">' +
        '<button type="button" class="hsk-pwa-confirm-danger" id="hsk-pwa-confirm-accept"></button>' +
        '<button type="button" class="hsk-pwa-confirm-cancel" id="hsk-pwa-confirm-cancel" data-pwa-confirm-cancel></button>' +
      '</div>' +
    '</section>';
  var confirmMounted = false;
  var confirmAcceptCb = null;
  var confirmLastFocus = null;
  function closeConfirm(runAccept) {
    if (confirmRoot.hidden) return;
    var cb = confirmAcceptCb;
    confirmAcceptCb = null;
    confirmRoot.hidden = true;
    if (confirmLastFocus && confirmLastFocus.isConnected && typeof confirmLastFocus.focus === "function") {
      confirmLastFocus.focus({preventScroll:true});
    }
    if (runAccept && typeof cb === "function") cb();
  }
  confirmRoot.addEventListener("click", function (ev) {
    if (ev.target.closest("[data-pwa-confirm-cancel]")) closeConfirm(false);
  });
  confirmRoot.querySelector("#hsk-pwa-confirm-accept").addEventListener("click", function () {
    closeConfirm(true);
  });
  document.addEventListener("keydown", function (ev) {
    if (!confirmRoot.hidden && ev.key === "Escape") {
      ev.preventDefault();
      closeConfirm(false);
    }
  });
  window.HskPwaConfirm = function (title, body, acceptText, cancelText, onAccept) {
    if (!confirmMounted) {
      document.body.appendChild(confirmRoot);
      confirmMounted = true;
    }
    confirmLastFocus = document.activeElement;
    confirmAcceptCb = onAccept;
    confirmRoot.querySelector("#hsk-pwa-confirm-title").textContent = title || "";
    confirmRoot.querySelector("#hsk-pwa-confirm-body").textContent = body || "";
    confirmRoot.querySelector("#hsk-pwa-confirm-accept").textContent = acceptText || commonLabel("action.continue") || "OK";
    confirmRoot.querySelector("#hsk-pwa-confirm-cancel").textContent = cancelText || commonLabel("action.cancel") || "Cancel";
    confirmRoot.hidden = false;
    confirmRoot.querySelector(".hsk-pwa-confirm-card").focus({preventScroll:true});
  };
}());
