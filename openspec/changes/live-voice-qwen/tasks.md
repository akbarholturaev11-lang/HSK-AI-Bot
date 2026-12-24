# Tasks

Packages 1 and 2 need no key and also improve today's Gemini conversation. Package 3 waits for the owner's Qwen key. Web changes ship to the PWA and Telegram together.

## 1. Words at once

- [ ] 1.1 Relay: `user_text`, `ai_text` and `turn` on `turn_complete`; the check in one ordered worker beside the voice loop; a short finish at the end of the conversation. Verify in `tests/test_android_live_voice_relay.py`: with a check that hangs, the words and the next turn's voice still arrive, and turns are saved in order.
- [ ] 1.2 Relay: an interrupted turn is saved with its words and cost; a turn without a reply records only its cost. Verify in the same file and in `tests/test_voice_practice_daily_limit.py`.
- [ ] 1.3 Web: bubbles drawn from the text events and filled by turn number, the typed line's correction included; state no longer taken from `turn_complete`. Verify in `tests/e2e/test_miniapp_live_voice.py` and `tests/e2e/test_iphone_pwa_voice_v8.py` (Chromium and WebKit), with new `?v=` tokens.
- [ ] 1.4 Android: the same in `LiveVoiceSocket.kt` and `VoiceViewModel.kt`; a late check changes neither the microphone nor the speaking state. Verify in `VoiceViewModelTest` and `LiveVoiceSocketTest`.

## 2. A voice without breaks

- [ ] 2.1 Web: a loud sound lowers the volume, only `interrupted` clears the queue. Verify in `tests/test_voice_live_audio.mjs`.
- [ ] 2.2 Web and Android: a reserve of about 150 ms before the first sound and after an underrun. Verify in `test_voice_live_audio.mjs` and `LiveVoicePlaybackBufferTest`.
- [ ] 2.3 Web: up to three reconnects as on Android, then recorded turns. Verify in the two e2e files of 1.3.
- [ ] 2.4 One log line per conversation without personal data or words: model, client, time to the learner's first words, time to the first sound, interruptions, reconnects and the reason of a refusal or an end. Verify in the relay test, then read three real conversations of the owner (iPhone, Telegram, Android) and tune 2.2.

## 3. Qwen behind the same relay

- [ ] 3.1 Probe (needs the key): a small script outside the app speaks the same sentences to both Qwen models from the production region. It records the words' delay, the time to the first sound, a typed line, an interruption, Uzbek, Russian and Tajik accents, and the billed tokens. Done when one model is chosen in `design.md` with the numbers.
- [ ] 3.2 `connect_qwen_live` in the shape the relay reads, with the level's pause and filtered noise; `websockets` pinned. Verify with the events recorded in 3.1 as fixtures.
- [ ] 3.3 The four settings, the choice per learner, the price line, and no opening without a price. Verify in `tests/test_android_live_voice_gate.py` and in a cost test against the tokens billed in 3.1.

## 4. A better teacher

- [ ] 4.1 Instructions: greet in one line, one question at a time, repeat a wrong sentence rightly and go on, use the lesson's words, pace and pause by level. One text for both models. Verify in the gate test that safety and level rules stay above the history.
- [ ] 4.2 The same ten dialogs (HSK 1 to 4, with planned mistakes, a pause in the middle, a noise and an interruption) on Gemini and Qwen, scored without knowing the model: clear Mandarin, tones, level, useful correction, naturalness. Done when the scores and the cost of 3 and 5 minutes are written in `design.md`.

## 5. Opening

- [ ] 5.1 The privacy page names the voice provider in every language it has, before anyone but the owner is on the list. Verify with the public site tests.
- [ ] 5.2 `Analytics Impact`: no new event; duration and cost keep their existing writers, the cost now with the Qwen model name. `Monitoring Impact`: existing `voice_practice` failure codes; a provider refusal is reported like today's relay failure. Verify with the `analytics-integrity` check.
- [ ] 5.3 The owner's id, then a few testers, then everybody by a separate word. Between the steps: first sound, breaks, reconnects and cost against ANDROID_LIVE_VOICE_PLAN.md §8.
- [ ] 5.4 Owner's acceptance on an iPhone, in Telegram and on an Android phone; then `NXT-002` goes to VERIFY and this plan to the archive.
