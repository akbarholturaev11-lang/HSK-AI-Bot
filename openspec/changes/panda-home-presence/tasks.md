# Tasks

## 1. Server facts and switch

- [x] 1.1 Add `recent_days` (today and four days before, studied/freeze/repair/none) to the freeze service, snapshot and Android/desktop map; verify with `tests/test_course_streak_freeze.py` (break never filled, week-start crossing).
- [x] 1.2 Add `ANDROID_DYNAMIC_APP_ICON_ENABLED` / `_ALLOWED_USERS` (default off) and `home_presence {version, dynamic_icon}` on the Android map; verify with `tests/test_android_course_api.py -k home_presence`.

## 2. Neutral contract

- [x] 2.1 Write the reference projection `app/services/home_presence.py` and the shared cases `tests/fixtures/home_presence_v1.json`; verify with `tests/test_home_presence.py` (priority, stable pick, recompute boundaries, no false risk, contract values).
- [x] 2.2 Freeze client goldens with `python -m scripts.export_home_presence_goldens --write`; verify `--check` reports current.
- [x] 2.3 Document the contract, state table and iPhone mapping in `docs/smart-reminders/panda-widgets-icons/HOME_PRESENCE_CONTRACT.md`; verify every state and variant key appears in it (`test_contract_doc_lists_every_state_and_variant`).

## 3. Copy and art

- [x] 3.1 Add the `home_presence` bundle in UZ/RU/TJ under `localization/android/main/` and generate it; verify `scripts/i18n_build_all_catalogs.py --check`, the baseline guard and `tools/check_strings_translated.py`.
- [x] 3.2 Compose 16 home poses and 8 icon faces from the web pack in `scripts/panda_presence_art.mjs` and export them through `scripts/sync_panda_pose_drawables.mjs`; verify `--check` and `tests/test_one_panda.py`.
- [x] 3.3 Draw calendar marks, the snow badge, frozen flame and eight adaptive state icons with the knot as monochrome; verify `HomePresenceResourcesTest` maps every contract key.

## 4. Android widgets

- [x] 4.1 Port the projection to `HomePresence.kt` with the engine adapter; verify `HomePresenceGoldenTest` passes every golden case.
- [x] 4.2 Add the 2×1 and 4×2 RemoteViews layouts, provider info and receivers; verify `assemblePlayDebug assembleDirectDebug` and `lintPlayDebug lintDirectDebug`.
- [x] 4.3 Render both from `WidgetCoordinator.render()` and schedule one boundary job at `recompute_minute`; verify `WidgetStoreTest` (legacy cache) and the unit suite.
- [x] 4.4 Render each golden frame in the real layouts for UZ/RU/TJ at the measured sizes (`android/tools/render_presence_gallery.py`, layoutlib); verify the saved gallery and `home_presence_text_fit.tsv` report no clipped, split or overflowing text.

## 5. Launcher icon and return

- [x] 5.1 Move the launcher entry to nine aliases with only the default one enabled, under the shipped name `.MainActivity`; verify `LauncherIconsTest` and `test_manifest_has_one_enabled_launcher_entry`.
- [x] 5.2 Keep an open lesson on a widget tap; verify `NavigationSessionTest`.
- [ ] 5.3 Device pass on Pixel, Samsung and Xiaomi: place both widgets, cold and warm tap, midnight, reboot, app update with widgets placed, account switch, offline, icon switch in background; verify a recorded home → widget/icon → lesson → result → home run. Steps and tools: `docs/smart-reminders/panda-widgets-icons/DEVICE_QA_TASK.md`, `HomePresenceLauncherTest`.

## 6. Integration

- [x] 6.1 Run `testPlayDebugUnitTest testDirectDebugUnitTest` and the Android Python guards; verify all pass.
- [x] 6.2 Confirm the release bundles carry no research material (`docs/`, ZIP, screenshots); verify by listing `bundlePlayRelease` / `bundleDirectRelease` contents.
- [x] 6.3 Apply the later reference findings W1–W9 (design table): the one-day no-repeat pick and a redraw on device language change; verify `test_one_day_never_shows_the_same_panda_or_line_twice` and the Kotlin `day_path` golden test.
- [x] 6.4 Self-review fixes: shipped launcher component name, alias names in suffixed builds, repair before a paused lesson, freeze until the evening step, recovery refresh for a stale card, 4.5:1 text contrast, free text band in the 2×1 snow; verify `tests/test_home_presence.py`, `LauncherIconsTest`, `WidgetRecoverTest` and the gallery.
- [x] 6.5 One story with the Smart reminder: refresh the cards after a handled push, remove a reminder about a finished day, keep an open lesson on a reminder tap, and tell a frozen streak as alive; verify `ReminderDecisionTest`, `NavigationSessionTest` and `tests/test_smart_reminder_messages.py`.
- [x] 6.6 Emulator finding: an icon switch showed both cards as an empty template for about a second; the first look is now the Panda and the app name. Verify `test_the_first_look_is_a_calm_card_without_empty_parts` and the gallery's `first_look`; the launcher itself is re-checked in 5.3.

## Workflow follow-up

- Widening `ANDROID_DYNAMIC_APP_ICON_ALLOWED_USERS` beyond internal ids needs owner approval after 5.3.
- Archive the change only after 4.4, 5.3 and 6.2 have evidence.
- W2–W4, W6 and W7 are owner decisions (reward, repair and session-end policy), not open tasks of this change.
