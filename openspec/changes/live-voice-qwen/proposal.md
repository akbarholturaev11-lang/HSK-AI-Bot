# Proposal

## Why

In a Live conversation the learner sees their own words and the partner's words late, sometimes many seconds after they were spoken, and the partner's voice can break off in the middle of a sentence. On 2026-12-24 the owner chose Qwen as the voice model and asked for one plan that makes AI Voice as good as it can be, without duplicates and without extra complexity.

This is the execution list of `NXT-002`. The quality targets stay in [ANDROID_LIVE_VOICE_PLAN.md](../../../docs/ANDROID_LIVE_VOICE_PLAN.md) §8 and are not repeated here.

## What Changes

- **Words at once.** The learner's words appear while they speak and the partner's words appear with the voice. Pinyin, translation and the correction are added to the same bubbles when they are ready.
- **The voice never waits for the check.** Today the relay stops reading the voice until the text check of the last turn is finished (up to 18 s; the limit was reached in production). The check moves beside the voice.
- **The voice does not break.** A noise in the room no longer cuts the partner on the web, both clients keep a short reserve of sound, and the web reconnects as Android already does.
- **The partner explains in the learner's language.** After a clear mistake, or when the learner asks, it explains by voice in Uzbek, Russian or Tajik and returns to Chinese. A correction said aloud is not repeated in the chat (owner, 2026-12-24).
- **An interrupted turn is kept.** Its words stay in the chat and its cost is counted. Today both are dropped.
- **Qwen as the voice model** behind the existing relay, opened by one list of users and closed by default. By the owner's word the code is written before it is tried on the real service. Gemini Live stays as the way back.
- **A better teacher.** Pace and pause length follow the HSK level, tested on the same dialogs for both models.

## Capabilities

### New Capabilities

- `live-voice`: what a learner sees and hears in a Live conversation, how it recovers, what it costs and how the voice model is chosen.

### Modified Capabilities

None.

## Impact

- **Server:** `app/api/android_live_voice.py`, `app/services/android_live_voice_service.py`, `app/services/qwen_live_service.py` (new, the Qwen connection only), `app/services/voice_practice_service.py` (the check's answer and a cost without a turn), one price line in `ai_usage_budget_service.py`, four settings. No migration and no new route.
- **Web (PWA and Telegram together):** `voice-live.js`, `voice-live-worklet.js`, `iphone-pwa-voice.html`.
- **Android:** `LiveVoiceSocket.kt`, `VoiceViewModel.kt`, `LiveVoicePlaybackBuffer.kt`. It reaches learners with the next release.
- **An installed older Android app** ignores the new events and keeps working as today.
- **Privacy:** learner speech goes to Alibaba Cloud (Singapore). The privacy page says so before the model is opened to learners.
- **Desktop** is frozen and untouched.

## Not Now

A screen redesign, a pronunciation or tone score (a transcript cannot prove a tone), conversations longer than 180 seconds, a second server region, a full-duplex model, an automatic switch between two voice providers inside one conversation, and new database tables. None of them is made harder.
