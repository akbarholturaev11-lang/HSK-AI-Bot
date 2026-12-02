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
- Monitoring Impact: register the new GET in the existing server ROUTE_MAP for sanitized api_5xx incidents/Admin Inbox. Native normal API failures render retry; no new native coverage claim. Preserve current reporter/diagnostic contracts; record justified exact-source/presentation exemptions where required.
- Graphify is unavailable; manually trace Profile → inbox → repository → native bearer → shared course/account reads and challenge Back paths.

## Risks / Trade-offs

- Cross-account exposure → server-owned actor, owner_clause and real isolation tests; session-owned native state.
- Delivery ACK confusion → no writes in the feed, assert stored transport timestamps unchanged.
- Payment leakage → existing coded reason projection only, no admin free text; preserve PWA tests.
- Play promotion → filter server rows and client checkout actions; test both channels.
- Bounded recent history is not an unlimited archive or unread count; no fake unread badge.

## Migration Plan

Additive GET and source update after focused backend/native checks. Revert the change to roll back; there are no persistent mutations. Public binary publication still requires separate owner device acceptance.
