# Android widget: illustration and text need separate space

- Cause: a full-frame illustration leaves no safe text area. Removing a dark panel or moving overlay text upward still covers the face. A later failed render can also leave older PNGs in the same test directory.
- Fix: allocate disjoint header/art cells, keep the selected modern transparent panda's aspect ratio, and share the actual native rounded header with the install preview. Use semantic high-contrast colors; no scrim or scene overlay.
- Risk: very small sizes and font metrics can clip captions. Decorative outline copies are not additional semantic text; hidden copies must not be counted as visible clipping.
- Prevention: `WidgetPersonalLayoutTest` measures visible localized text and real panda rectangles at all three sizes/themes, asserts no intersection and verifies the actual counter/font. Use a fresh `widgetQaOutput` per run, require the final successful result and inspect only PNGs from that run. Legacy wording may use its existing max-lines ellipsis; real personal copy has its own non-truncation guard.

## Explicit redraw must advance the observed clock

- Cause: Glance 1.1.1 does not restart an active `provideGlance` on `update`. With unchanged Preferences, a plain `ZonedDateTime.now()` inside skipped composition can leave an expired personal phase visible even after an explicit redraw. Launcher accessibility can also expose widgets on hidden pages; those nodes are not visible host proof.
- Fix: observe an in-process render clock and advance it on coordinator redraw, initial composition, provider update and host resize. Existing expiry/day/zone resolvers then run again without changing stored proof or starting any timer, network call or notification.
- Risk: Android may still display the last RemoteViews until the OS permits another update. This fix does not promise an exact-time alarm or immediate offline revocation.
- Prevention: the QA-only, opt-in `WidgetLauncherTest` uses actual system pin/resize, requires visible nonempty node bounds, expires accepted synthetic proof without changing stored data and checks the real launcher after redraw. It also exercises a real zone/day broadcast, logout/relink, unknown wire data and normal unauthenticated tap with reminders OFF and notification permission denied. Keep synthetic fixture acceptance distinct from real-account, signed-build and provider delivery checks.


## Launcher resize must reserve an actual panda cell

- Cause: responsive-size buckets use a representative size; weighted art next to an embedded native header can collapse at small launcher dimensions. Copy-only assertions did not detect a missing panda.
- Fix: use exact launcher dimensions, reserve an explicit art width/height and give compact captions one line.
- Risk: launcher minimum sizes and font metrics still vary; test real RemoteViews rather than a Compose-only preview.
- Prevention: `WidgetLayoutTest.pandaKeepsVisibleSpaceThroughLauncherResize` checks seven sizes, UZ/RU/TJ, 100%/130% type, stale/active states, nonzero panda pixels and disjoint text/art bounds.

## A notification choice is not delivery eligibility

- Cause: a temporary deletion-pending response discarded pending ON and wrote local OFF; default installs also needed a second app primer. The notification switch was additionally disabled during an unrelated language save. CAS refusal could discard a valid ON after an unrelated preference update.
- Fix: persist the phone choice separately, keep pending work through temporary refusal, initialize after OS permission, and rebase only definite CAS failures while respecting a newer user OFF. Explicit ON can enable account master through the existing CAS API. Frozen pre-upgrade bodies remain unchanged; the switch stays usable during language and notification writes.
- Risk: a selected ON is not evidence of successful delivery. Server account/deletion, claim, dedupe and OS permission guards still apply. No public APK release is implied by source promotion.
- Prevention: `SmartPreferenceBridgeTest` covers OS/default/explicit OFF, offline/deletion retry, lost ACK, unrelated CAS vs concurrent user OFF, old serialized request bodies, and replacement-account races.
- Analytics Impact: existing authenticated widget/open events and their dedupe/storage remain; preference/delivery conversion metrics remain unavailable rather than inferred from the switch.
- Monitoring Impact: normal preference synchronization refusals retain worker retry. No new provider IO or failure category; exact-source coverage exemptions record the narrow change without claiming notification-specific Admin Inbox coverage.
