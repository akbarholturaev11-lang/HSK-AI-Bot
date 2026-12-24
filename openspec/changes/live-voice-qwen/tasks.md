# Tasks

Packages 1 and 2 need no key and also improve today's Gemini conversation. The Qwen code of package 3 is closed by default and waits for the owner's key to be tried. Web changes ship to the PWA and Telegram together.

## 1. Words at once

- [x] 1.1 Relay: `user_text`, `ai_text` and `turn` on `turn_complete`; the check in one ordered worker beside the voice loop; a short finish at the end of the conversation. Verified in `tests/test_android_live_voice_relay.py`: with a check that hangs, the words and the next turn's voice still arrive, and turns are saved in order.
- [x] 1.2 Relay: an interrupted turn is saved with its words and cost; a turn without words records only its cost. Verified in the same file and in `tests/test_voice_practice_ai_transaction.py`.
- [x] 1.3 Web: bubbles drawn from the text events and filled by turn number, the typed line's correction included; state no longer taken from `turn_complete`. Verified in `tests/e2e/test_iphone_pwa_voice_v8.py` (Chromium only), the page both web hosts share.
- [x] 1.4 Android: the same in `LiveVoiceSocket.kt` and `VoiceViewModel.kt`; a late check changes neither the microphone nor the speaking state. Verified in `VoiceViewModelTest`; `LiveVoiceSocketTest` compiles and needs a device or emulator to run.

## 2. A voice without breaks

- [x] 2.1 Web: only `interrupted` clears the queue; the loudness check in the browser is removed. Verified in `tests/test_voice_live_audio.mjs`.
- [x] 2.2 Web and Android: a reserve of about 150 ms before the first sound and after an underrun. Verified in `test_voice_live_audio.mjs` and `LiveVoicePlaybackBufferTest`.
- [x] 2.3 Web: up to three reconnects as on Android, then recorded turns. Verified in `test_voice_live_audio.mjs` and the e2e file of 1.3.
- [x] 2.4 One log line per connection without personal data or words (`LIVE_VOICE`): client, model, continued or new, seconds, turns, interruptions, median time from the learner's last words to the first sound, and the reason of a refusal or an end. Verified in the relay test.
- [ ] 2.5 Read that line and listen to three real conversations of the owner (iPhone, Telegram, Android), then tune 2.2.

## 3. Qwen behind the same relay

- [ ] 3.1 Probe (needs the key): a small script outside the app speaks the same sentences to the model from the production region. It records the words' delay, the time to the first sound, a typed line, an interruption, `server_vad` against the semantic modes, **spoken Uzbek, Russian and Tajik**, and the billed tokens. Done when the numbers and the decision for each language are in `design.md`.
- [x] 3.2 `connect_qwen_live` in the shape the relay reads; `websockets` pinned. Verified in `tests/test_qwen_live_voice.py` against a local imitation of the service only.
- [x] 3.3 The four settings, the choice per learner, the price line, and no opening without a key, an address or a price; closed by default. Verified in the same file.
- [ ] 3.4 Replace the imitation's events with the ones recorded in 3.1 and compare our cost with the billed tokens.

## 4. A better teacher

- [x] 4.1 Instructions for both models: the partner explains a clear mistake, or whatever the learner asks, in the learner's language; a correction said aloud is not repeated in the chat but stays stored. Verified in the gate test and `tests/test_voice_practice_ai_transaction.py`. How well a model follows it is heard in 4.3.
- [ ] 4.2 Pace and pause by level, once for both models.
- [ ] 4.3 The same ten dialogs (HSK 1 to 4, with planned mistakes, a question in the learner's language, a pause in the middle, a noise and an interruption) on Gemini and Qwen, scored without knowing the model: clear Mandarin, tones, level, useful correction and explanation, naturalness. Try the learner's language in the input hint here. Done when the scores and the cost of 3 and 5 minutes are written in `design.md`.

## 5. Opening

- [ ] 5.1 The privacy page names the voice provider in every language it has, before anyone but the owner is on the list. Verify with the public site tests.
- [x] 5.2 `Analytics Impact`: no new event and no changed one. Existing numbers become more complete: an interrupted turn now counts as a turn, and the cost of interrupted and wordless replies is now recorded, on Qwen with its own model name. `Monitoring Impact`: the existing `voice_practice` failure codes; a Qwen failure is reported like today's relay failure, and a browser connection that is picked up again still reports `live_socket_closed`. That server-side voice failures reach the Admin Inbox is now proven on PostgreSQL (`tests/test_monitoring_server_chain.py`). Verified with `scripts/check_analytics_coverage.py` and `scripts/monitoring_coverage.py`.
- [ ] 5.3 The owner's id, then a few testers, then everybody by a separate word. Between the steps: first sound, breaks, reconnects and cost against ANDROID_LIVE_VOICE_PLAN.md §8.
- [ ] 5.4 Owner's acceptance on an iPhone, in Telegram and on an Android phone; then `NXT-002` goes to VERIFY and this plan to the archive.
