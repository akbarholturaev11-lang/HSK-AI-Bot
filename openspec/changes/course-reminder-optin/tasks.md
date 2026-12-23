# Tasks

Owner task and approval of the drawn screens: 2026-12-23. A checkbox records verified local evidence only.

## 1. Server

- [x] 1.1 `course_optin.py`: the rules, the counts, the reports, the own-OFF check. Evidence: `tests/test_course_optin.py`, every number at its edge.
- [x] 1.2 The block on the PWA and Android maps and completions; the field on their preferences calls; Telegram refused. Evidence: the same file, on SQLite and PostgreSQL 16, through the real transports.
- [x] 1.3 Flag off: no block, nothing recorded.
- [x] 1.4 Events, `android_widget_removed`, monitoring sites, registries.

## 2. Reminder screens (Android and iPhone PWA)

- [x] 2.1 E7 and the iPhone steps, E8–E10, E12; the automatic windows closed where the feature is open. Evidence: `tests/e2e/test_pwa_optin.py` (Chromium, the server's own rules behind the page), `ReminderOptinTest.kt`, layoutlib pictures of the Android screens in UZ/RU/TJ at 320, 390 and 430 dp, dark theme and 1.6 font. No real phone and no WebKit yet: 6.1.

## 3. Onboarding (Android and iPhone PWA)

- [x] 3.1 E1; E2 on Android. Evidence: `tests/e2e/test_li_onboarding_optin.py` and `tests/e2e/test_pwa_optin.py` (Chromium), `OnboardingViewModelTest.kt`, `ReminderOptinTest.kt`, `WidgetPinTest.kt`, `WidgetStoreTest.kt`, layoutlib pictures in UZ/RU/TJ at 320, 390 and 430 dp, dark theme and 1.6 font beside the approved drawing (`docs/learning-retention/opt-in-screens/onboarding-asks-uz.jpg`). No real phone, launcher or WebKit yet: 6.1.

## 4. Widget offers (Android)

- [x] 4.1 E3–E6, E13, `android_widget_removed`; the daily offer closed where the feature is open. E4 without the reward (5.2). Evidence: `ReminderOptinTest.kt`, `WidgetPinTest.kt`, `WidgetStoreTest.kt`, `tests/test_course_optin.py`, layoutlib pictures in UZ/RU/TJ at 320, 390 and 430 dp, dark theme and 1.6 font beside the approved drawing (`docs/learning-retention/opt-in-screens/widget-offers-uz.jpg`). No real phone or launcher yet: 6.1.

- [x] 4.2 E14 as an offer; the scenes, E14 and E15 themselves are `openspec/changes/widget-panda-collection`. Evidence there.

## 5. Later

- [ ] 5.1 E11 after a friends' streak exists.
- [ ] 5.2 The reward after the 2× XP mechanism exists.

## 6. Acceptance

- [ ] 6.1 Real devices: iPhone PWA and Android (one Xiaomi).
- [ ] 6.2 14 days after the switch-on: share of permissions, next-day return, own OFF.
