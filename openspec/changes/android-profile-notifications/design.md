## Context

See proposal.md. PWA merges CourseNotificationService, account_notice_deliveries and ten reviewed payments. Android already has native bearer auth and a separate challenge UI. The PWA account read is inline in pwa_auth.py; extract it without changing its response contract. Current root HEAD is recorded by Git, not duplicated here.

## Goals / Non-Goals

Goals: semantic PWA inbox parity, minimal native integration, safe bounded read. Non-goals: unread/read persistence, new senders, FCM changes, payment mutations, desktop or public APK release.

## Decisions

- Share the existing account projection between PWA and native instead of duplicating payment/privacy rules. Course feed remains its existing service (8 rows); account rows 20 and reviews 10; newest submitted receipt alone determines retry eligibility.
- Add one native GET with native owner resolution, no-store and fail-closed Play filtering. No external IO, migration, pagination or broad course-map fetch is needed for these bounded feeds.
- Keep native inbox state in a session-owned ViewModel and list state above child navigation; first open and explicit refresh fetch once. Profile remains in the existing SaveableStateHolder.
- Reuse bundled UZ/RU/TJ copy, 48dp icon targets, existing scene/list/header components. Challenges retain existing respond/start screens and a focused challenge-only load.
- Analytics Impact: read-only projection/navigation, no delivery/open/conversion claim; existing authenticated notification-open telemetry remains unchanged. Inbox usage has no verified KPI and remains unavailable.
- Monitoring Impact: register the GET in server ROUTE_MAP and explicitly report unexpected read exceptions before returning 503 (the middleware deliberately ignores 503). Tag native 5xx/decode failures with notifications/app in the existing bearer intake. Real PostgreSQL/Admin Inbox chain tests cover both paths; no FCM/provider/OS-delivery coverage is inferred. Expected offline/timeout/refusal remains a local retry state. Profile/rating package exemptions apply only to unchanged app-shell/reward diagnostics.
- Graphify is unavailable; manually trace Profile → inbox → repository → native bearer → shared course/account reads and challenge Back paths.

## Risks / Trade-offs

- Cross-account exposure → server-owned actor, owner_clause and real isolation tests; session-owned native state.
- Delivery ACK confusion → no writes in the feed, assert stored transport timestamps unchanged.
- Payment leakage → existing coded reason projection only, no admin free text; preserve PWA tests.
- Play promotion → filter server rows and client checkout actions; test both channels.
- Bounded recent history is not an unlimited archive or unread count; no fake unread badge.

## Migration Plan

Additive GET and source update after focused backend/native checks. Revert the change to roll back; there are no persistent mutations. Public binary publication still requires separate owner device acceptance.

## UI review against hsk-ai-ui

Authority: `.agents/skills/hsk-ai-ui/SKILL.md` and its layout, spacing, typography, iconography, surfaces, buttons, component composition and data-state references. The inbox is a dedicated history/list surface in the Reports family; Profile keeps its existing Settings/dashboard entry structure.

- Use `PompSpacing` for the changed layout, the existing theme-aware `PompColors` and native semantic typography. Back/refresh/bell retain native 48dp hit targets and neutral flat icons. Challenges use a plain navigation row. Removing the Rating bell keeps its toolbar at the same 48dp minimum as Profile so the header does not collapse.
- Notification text and payment facts are the primary records, so they remain fully readable rather than using the optional-description clamp. Metadata uses the 14sp body role; dates follow the selected locale.
- The initial skeleton uses the shared skeleton primitive with notice-shaped title/body/date slots, scalable line heights and no fabricated avatar, value or raised card. Refresh keeps existing row positions. Loading, title and errors have accessibility semantics. A measured bottom error/retry surface stays visible independently of list scroll, reserves its own clearance and keeps existing rows in position; the header refresh is replaced with an equal-size spacer during errors so there is one recovery action.
- `InboxNavigationTest` captures synthetic empty/loading/data/error screens in UZ/RU/TJ, both light/dark themes at 390dp/normal type and 320dp/200% type. The regression action pulls the screenshots into its existing Android test reports. These captures require visual review; source or compile checks alone are not a 100% visual-compliance claim.

### Emulator evidence handling

The first full emulator runs passed all three Inbox cases but found an Espresso root-focus failure in checkout and three Activity-focus timeouts in lesson settings. Their existing outcome assertions remain. Compose test semantics are not necessarily exposed through UIAutomation's accessibility tree, so these checks assert the drawn Compose content and send native Back through InputManager instead of selecting an obscured Activity root. Gradle uninstalls QA APKs after connected tests, deleting app-owned external files; synthetic visual captures therefore use MediaStore Pictures, which survives uninstall. The report wrapper always captures those inbox images and preserves the original nonzero test status; four Python cases verify that capture cannot mask failure. Report replacement on reruns prevents stale visual evidence.
