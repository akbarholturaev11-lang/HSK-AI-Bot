# Panda · editable Rive proof

A non-production vector rig for the existing HSK AI Panda. The base geometry is
adapted from [the app’s canonical Panda SVG][canonical], not Duolingo artwork.
The cream face, dark eye patches, ears, cheek marks and small outline belong to
the same character. One 124×130 artboard contains named editable vector parts,
separate forelimb bone pivots, head and torso pivots, eye/blink controls,
expressions, and authored timing/easing. It uses no scripts or remote assets.

## Data contract

Artboard: **Panda**. State machine: **HSK Panda**. View model: **PandaMotion**,
with a **Default** instance.

| Host property | Type | Expected preview |
| --- | --- | --- |
| `correct` | Trigger | Quick affirming nod with a small raised paw |
| `wrong` | Trigger | Gentle head tilt and concerned brows; no punishment |
| `hint` | Trigger | Lean and lift a single paw |
| `streak` | Trigger | Brief spring with star accents |
| `complete` | Trigger | Higher jump, arm accents and longer settle |
| `viseme` | Number, integer 0–3 | 0 restores the current expression; 1=open, 2=wide, 3=rounded |

Body reactions return to breathing/blinking idle; mouth poses run on an
independent machine layer. The host should use actual lesson events and set
mouth poses from an audio clock/validated timings, reset them on stop/navigation,
and use value 0 when there are no timings. This file demonstrates that control;
it does not provide phoneme alignment, audio, or production integration.

## Offline verification

With the official Rive CLI (verified locally with **1.14.1**) and Python 3:

```bash
RIVE_CLI=/absolute/path/to/rive bash design/panda/rive/verify.sh
```

The script verifies and inspects the project, then uses native Rive headless
rendering to exercise every trigger and mouth input. It creates 11 screenshot
proofs in a new temporary directory and uses an isolated Rive profile with usage
analytics off. Nothing runs against the app or a user account. For optional
interactive editing/preview: `rive design/panda/rive`.

This is editable RML, not a signed `.riv` or a designer handoff `.rev`. Export
and editor workspace push are separate authenticated operations. SVG/CSS stays
the app fallback. Do not switch the app runtime until a signed artifact is
reviewed and Play/Direct, installed iPhone PWA, and Telegram Mini App are verified
for idle, transitions, theme, low-end performance, reduced motion and fallback.

[canonical]: https://github.com/akbarholturaev11-lang/HSK-AI-Bot/blob/b5199c29587648970d9ecf8544fd42f61b32f1a2/app/static/assets/characters/hsk-character-pack.js#L58-L79
