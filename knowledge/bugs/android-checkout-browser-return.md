# Android checkout browser return and regional prices

## Cause

Direct checkout polled the invoice after resume but did not distinguish a real
return from the external payment browser. Pending invoices kept a perpetual
spinner; a status read disabled Back, and a retained email step took priority
over exiting the invoice. The provider and reused manual model also rendered
before their separate country effects settled, briefly exposing old prices.

## Fix and invariants

- Only a successful allowlisted browser launch followed by pause/resume requests
  a return. Recheck the same invoice; a verified paid, pending or terminal status
  returns to the original section, whose existing close callback reloads access.
  Unknown replies remain recoverable. Browser navigation never grants Pro,
  cancels an invoice or starts another one.
- Pending checks leave Back/Return usable. A spinner represents an active read.
  Server-confirmed failures keep the existing failure event.
- Hold regional prices until the shared country is reconciled, including after
  a late manual overview. Unsupported manual prices show the existing unavailable
  state. Provider amounts, manual amounts and invoice currency are unchanged.
- Ordinary pronunciation, picture review and Starter 0 reuse their existing
  recording/permission/skip actions in a footer outside the scrolling material.
  Grading, picture answer reveal, bonus and progress rules are unchanged.

## Regression coverage

`LavaCheckoutViewModelTest` covers paid/unpaid/failed/cancelled/expired returns,
an already-running status read, unacknowledged responses, event preservation and
no duplicate start. `NativeLavaCheckoutTest` exercises native lifecycle return
and exiting during a delayed status read. `SubscriptionCheckoutHostTest`
switches repeatedly between RUB Lava and TJS/CNY manual snapshots without a new
overview or invoice. `LessonUiContractTest` measures all three microphones in
the bottom screen area for UZ/RU/TJ at normal and 200% text sizes.

Analytics Impact: reuse the existing authenticated Direct attempt events,
`checkout_failed` and dismissal path. Invoice start/paid attribution remains
server-owned; no metric, denominator, persistence or Admin projection changes.
Lesson actions/results use the same callbacks and writes.

Monitoring Impact: existing `checkout_payments/payment` tagged transport,
authenticated Android diagnostics and Admin diagnostic Inbox remain unchanged.
No route, failure code, intake or provider call is added. Normal pending and
browser cancellation are business/navigation outcomes, not new incidents.
Starter 0 changes presentation only; its existing feature-specific monitoring
remains not_instrumented, documented in the refreshed Foundation UI exemption.

Scope: Android source and synthetic JVM/Compose verification. This does not
establish a signed APK rollout, physical-device recording or a real Lava charge.

## Reopening an abandoned pending invoice

- Sabab: a new Direct checkout host restores the canonical pending ID, but its
  only escape led back to the app. Reopening Pro restored the same waiting page;
  the old payment URL was not available after host recreation.
- Fix: the pending page's explicit Other plans action joins/rechecks the owned
  invoice. An acknowledged pending result leaves that invoice's UI and reloads
  canonical plans; only this exact ID is ignored within the current opening.
  Preserve region, plan, email and attribution. Reset the email step and show
  all terms on a limit entry. A later purchase still requires a separate tap.
- Risk: leaving the UI does not cancel the provider invoice, expire financial
  facts or claim payment failure. Its webhook can still grant the real purchase.
  Paid/unknown replies cannot unlock another checkout; failed overview reads
  keep the existing uncertainty fence, and another pending ID is restored.
  Server sales, subscription/chargeback/manual-receipt and rate guards remain
  authoritative; no payment API or database policy changes.
- Prevention: keep status/overview acknowledgement and duplicate-start guards.
  The pending footer has exactly two actions: primary Check payment and
  secondary Other plans. Header Back remains available during a status read.
  Existing status/paid/failure and navigation tests retain their coverage;
  no additional test cases are included, per the owner request.

Analytics Impact: reuse existing authenticated selection/start/paid attribution.
Returning to plans is navigation, not a failed or cancelled payment; it emits
no invented financial event. The existing checkout registry records this scope.

Monitoring Impact: existing `checkout_payments:android`, `DiagTags.PAYMENT`
status/overview transport, authenticated diagnostics and Admin diagnostic Inbox
remain applicable. No new endpoint, provider call type, failure code or intake;
normal pending/navigation does not become an incident.
