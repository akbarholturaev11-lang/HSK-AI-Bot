# Tasks

A checkbox records verified local evidence only.

## 1. Implementation

- [x] 1.1 The rule and the closed switch (`app/services/learner_zone.py`), and its use wherever a phone's offset is kept.
- [x] 1.2 Mini App and PWA: the clock beside the zone in the map, the rating, the invite and both onboardings; the named zone in the study time and the Smart zone.
- [x] 1.3 Android: `LearnerZone`, followed by the widgets, the Smart bridges, the push registration, the study time, the quests and the dates on screen.
- [x] 1.4 Zones compared by their clock on the phone and in the reference for the widget.
- [x] 1.5 Countdowns by the server's clock: `AppClock` on Android, `serverNow()` on the page.

## 2. Tests

- [x] 2.1 `tests/test_learner_zone.py`: the rule, the owner's 5,000 cases, the closed switch, old clients, every endpoint and page.
- [x] 2.2 `tests/test_android_course_api.py`: the real map request, closed and open.
- [x] 2.3 `tests/smart_preferences_client.js`: the Mini App's saved zone.
- [x] 2.4 Android `LearnerZoneTest`, `SmartPreferenceBridgeTest`, `SmartStudyBridgeTest`, `WidgetPersonalContextTest`.
- [x] 2.5 `ServerClockTest` and the page's own function for the countdowns.
- [x] 2.5a `ShortAccessTest`: a profile that came before the course map (Q-3 of the emulator report).
- [x] 2.6 The real server in the lab with a stand-in phone (Moscow, two hours ahead): the day and the reminder are Tashkent's.

## 3. Acceptance

- [ ] 3.1 Pull request with required CI green.
- [ ] 3.2 Emulator: Moscow chosen, the clock moved two hours; the day, the reminder and the last-hour clock follow Tashkent (`docs/smart-reminders/DEVICE_QA_TASK.md`).
- [ ] 3.3 Opened on the owner's word, after the Android build that carries it is in use.
