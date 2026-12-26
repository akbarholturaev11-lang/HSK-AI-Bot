# Proposal

## Why

Owner request 2026-12-25: a place where a learner watches short serial Chinese videos the way people watch Reels, and learns from them. Today two tabs do one job: Practice (six tools) and AI Voice (one button). They become one tab, «Trenirovka», and the freed tab becomes the series, «Lenta».

Owner decision 2026-12-26: we do not draw the videos. The owner gives a film, also a long one, and an agent finds its interesting places, cuts it into parts, prepares the texts, uploads and opens them. What the owner gives counts as the owner's own; no papers are asked for.

It needs an OpenSpec change because it adds tables, a limit and a navigation change on three clients. It relies on `AGENTS.md`, `docs/PERFORMANCE_PWA_PROGRESSIVE_LOADING.md`, the analytics and monitoring contracts, and takes the "saved words" part of NEXTATION NXT-007.

## What Changes

- **Tabs:** Course / **Lenta** / **Trenirovka** (centre) / Rating / Profile.
- **Trenirovka:** the AI voice call, the dictionary, the HSK test, recognition, pronunciation, mistakes. Every old link to Practice or AI Voice opens it.
- **Lenta:** parts of about half a minute, cut from films the owner gives. The picture is on top; hanzi, pinyin, meanings and a translation run under it. A tap on a word explains it, plays it and can save it. One check ends a part, then «Davomini ko‘rish». A swipe goes to another series.
- **Questions:** ready ones answer without AI; a typed one goes to the existing assistant.
- **One switch, off by default.** Off means every client looks and behaves as today.

**Not in this change:** the Learning Loop, Shop, XP and streak rules, Desktop, comments, learner videos, videos embedded from YouTube or another site.

## Capabilities

### New Capabilities

- `training-hub`: the Trenirovka tab.
- `story-series`: Lenta, with its words, questions, check, limit, saved words and measurement.

### Modified Capabilities

None under `openspec/specs/`.

## Impact

| Client | Effect |
|---|---|
| Learner PWA and Telegram Mini App | Full scope, always together |
| Android Direct and Play | Full scope in a new release; Play shows no Pro offer. Older versions keep today's tabs |
| macOS / Windows | Frozen; the shared text catalog must still build |

**Rollback:** the switch. New tables are additive and stay.
