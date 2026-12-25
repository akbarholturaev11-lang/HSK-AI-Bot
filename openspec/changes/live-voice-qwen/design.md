# Design

## Context

What the source does today (read on `626c1059`):

| What the learner notices | Cause | Where |
|---|---|---|
| Their words appear late | The transcript is collected but sent only in `turn_complete`, after the partner's whole reply and the text check | `android_live_voice.py`, `send_to_android` |
| The partner is silent or late in the next turn | `process_live_turn` is awaited inside the loop that reads the voice; its check may take 18 s | same loop; `voice_practice_service.py`, `process_live_turn` |
| The partner breaks off mid-sentence (web) | 80 ms of any loud sound clears the queued voice on the phone, even when the model does not hear a turn and goes on speaking | `voice-live-worklet.js` → `voice-live.js`, `interrupt()` |
| Small gaps in the voice | Playback starts with a reserve of 20 ms on the web and none on Android | `voice-live.js`, `play()`; `LiveVoicePlaybackBuffer.kt` |
| Live ends for good after a short network loss (web) | The web falls back to recorded turns at once; Android tries three times | `iphone-pwa-voice.html`, `onerror`; `VoiceViewModel.kt` |
| An interrupted turn vanishes and its cost is not recorded | `interrupted` empties the reply, and a turn without a reply is dropped with its usage | `android_live_voice.py` |
| A correction of a typed line is never shown in Live (web) | The learner's bubble is skipped together with its correction | `iphone-pwa-voice.html`, `appendTurn` |

The first two are certain from the code. How much the third to fifth weigh on a real phone is measured in task 2.4.

## Goals / Non-Goals

**Goals:** the smallest change that removes each cause above, one relay for both models, old Android apps unharmed.

**Non-Goals:** see "Not Now" in the proposal.

## Decisions

### Two new events, the old one stays

- `user_text {turn, text}` and `ai_text {turn, text, final}` carry the full text so far, never a piece, so a lost or repeated event cannot spoil a bubble. `ai_text` with `final` also means that the reply has ended. Turns are numbered from 1 on every connection.
- `turn_complete` keeps every field and gains `turn`. A new client uses it to fill the bubbles of that turn.
- An older Android app ignores unknown event types and draws its bubbles from `turn_complete`, so no version negotiation is needed. The one difference it can notice: a line typed within a second or two of the last reply may be shown twice, because the check of that reply now arrives later than the reply.

Rejected: sending pieces (each client would need its own joining rules) and a second enrichment event (it would repeat `turn_complete`).

### The check runs beside the voice, in order

One worker per connection takes finished turns from a queue and calls the existing `process_live_turn`. Turns stay in order and the row is written by one writer, so `history` needs no new locking. When the conversation ends the worker gets four seconds: after 1.5 s the waiting turns are stored without their check, and the request for the result waits until the relay has released the session. A page that leaves Live keeps asking for the switch for longer than that. The access, budget and cost checks inside it still end the conversation as today, at most one turn later.

`turn_complete` no longer means "now listening". Both clients take their state from `ai_text final`, `interrupted` and playback, so a late check cannot unmute a microphone or change the orb.

### Interruption is the model's decision

Only `interrupted` clears the queue. The loudness check in the browser is removed, so the web now behaves like Android, which never had one. Lowering the volume on a loud sound was considered and rejected: without good echo cancellation the partner's own voice would make it go up and down.

### A reserve of sound

Playback starts after about 150 ms of sound and again after an underrun. The number is tuned in task 2.5. It is paid once per reply, not per piece.

### The partner explains in the learner's language

The instructions name two cases, for both models: a clear mistake (one short sentence in the learner's language, then the right Chinese sentence, then the conversation goes on) and a request for an explanation, in any language. Everything else stays Chinese, and the HSK level limits only the Chinese.

The text check says whether the partner's words already corrected the mistake (`partner_corrected`). If so, the correction is stored for the result screen and mistake review but not sent to the chat. If the partner let the mistake pass, the chat shows the correction as before. The decision is made once, on the server, so installed apps follow it too. Recorded turns keep their correction in the chat: their voice reads Chinese only.

The input hint stays `zh-CN`. It protects the learner's Chinese; a question asked in Uzbek, Russian or Tajik is understood by the model, which hears the sound itself, but its text in the chat may be wrong. Adding the learner's language to the hint is tried in task 4.3 with the real service.

### Qwen speaks the relay's language

`connect_qwen_live` offers the two methods the relay already uses (`send_realtime_input`, `receive`) and yields the same shape as the Gemini session. The relay, its limits, lease, authentication and tests stay one. The connection uses the `websockets` package, which `google-genai` already brings; it is pinned.

The events were read from Alibaba's official client (`dashscope` 2.1.7) and Model Studio pages, and the code was tested only against our own imitation of the service. Qwen ends a turn after 800 ms of silence (`server_vad`); its semantic modes are compared in task 3.1. No voice is named, so the model's default is used.

The code supports the first model below. The second is added only if task 3.1 prefers it. Prices are equal (Singapore, per 1M tokens: audio in $0.93, audio out $1.87):

| | `qwen-audio-3.1-realtime-flash` | `qwen3.8-omni-flash-realtime` |
|---|---|---|
| Words of the learner while speaking | yes | yes |
| Typed line in a conversation (our keyboard) | documented (`input_text`) | the documentation allows only tool results |
| Text of a spoken reply | free | billed |
| Audio tokens per second, in / out | 12.5 / 12.5 (model family rule) | 7 / 12.5 |
| 3 minutes, our estimate | about $0.029 | about $0.024 |
| Tokens per minute, Singapore | 100,000 | 2,000,000 |

The first one is the leading candidate because the voice screen lets a learner type. Gemini 3.8 Live costs about $0.144 by the same estimate. Facts are from the Alibaba Cloud documentation as found by search on 2026-12-24 and are confirmed by the probe, not by this table.

### Four settings, one switch

`QWEN_API_KEY`, `QWEN_REALTIME_URL` (Singapore workspace), `QWEN_LIVE_MODEL` and `QWEN_LIVE_ALLOWED_USERS` (empty = off, ids, or `*`), the same form as the existing Live list. A listed learner gets Qwen, everybody else keeps Gemini. The existing Live switches still decide whether Live opens at all. Qwen without a key, a `wss://` address or a price in the cost table is treated as not configured and the learner stays on Gemini, so the $0.15 limit can never be blind.

### Reconnect

Qwen has no resumption handle in what we found. The relay already puts the last six turns into the instructions, and that carries the conversation over for both models.

### Teacher settings per level

The pause that ends a learner's turn is longer for HSK 1 and 2 than for HSK 3 and 4, and the pace is slower. Both live beside `_level_guidance`, once for both models. Not built yet: the right numbers need real calls.

## Risks / Trade-offs

- [**Qwen may not speak Uzbek or Tajik.** The Model Studio page of `qwen-audio-3.1-realtime-flash` lists 14 languages with Russian, but without Uzbek and Tajik; the Omni model lists 29 output languages, also without them. Google lists both for Gemini Live in one document and leaves them out of another] → heard in task 3.1; until then `*` is not set for Qwen, and Uzbek and Tajik learners stay on Gemini.
- [An explanation makes a reply longer, so a call costs somewhat more] → at most one sentence for a mistake and three for a question; seen in the cost of task 4.2.
- [The server is in the US West region and the model in Singapore, so every reply crosses the Pacific and back] → measured in 3.1 before anything is opened; if the targets are missed the model is not opened and the owner decides.
- [No independent test of Qwen's Mandarin for learners was found] → the blind comparison in 4.2 decides, not the price.
- [Live words can change while the learner speaks] → the bubble shows the current text and settles with `final`.
- [A check that arrives after the next turn began] → it fills its own turn by number.
- [100,000 tokens per minute] → enough for about ten conversations at once by our estimate; watched in 5.3, raised with the provider before a wide opening.
- [The Alibaba Cloud account or key is refused] → packages 1 and 2 need no key and help Gemini at once.

## Migration Plan

Package 1 and 2 go out first, web at once and Android with its release. Qwen opens for the owner's id, then for a few testers, then for everybody by a separate word. The way back is to empty `QWEN_LIVE_ALLOWED_USERS`; new conversations use Gemini again.
