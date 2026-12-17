# Shared web parity

## Purpose
Run one web product on the Telegram Mini App and the iPhone PWA, keep real platform differences apart, keep rewards and ads server-owned, and add useful microinteractions on the web and Android.

## ADDED Requirements

### Requirement: Shared features on both web hosts
Inline Pro, the exit discount, Shake Report, XP/Streak detail sheets, the learning result and adaptive local grading SHALL run from the same web code in Telegram and the PWA, each through its own authenticated transport. Payment, entitlement and grading authority SHALL stay on the server.

#### Scenario: Telegram limit reached
- **WHEN** a server-confirmed limit is reached in the Telegram Mini App
- **THEN** the shared inline Pro sheet opens and the subscription page stays the fallback.

#### Scenario: Telegram Pro from Profile or the paywall
- **WHEN** a Telegram learner without Pro taps Pro on Profile or the paywall
- **THEN** an unused trial is offered first in the shared trial scenes, otherwise Telegram's own subscription page opens in the course's in-page checkout layer with its own signed transport, and the bot's direct subscription page is unchanged.

#### Scenario: Telegram practice and AI Voice
- **WHEN** a Telegram learner opens Recognition, Pronunciation, Test, Mistakes or AI Voice from the course
- **THEN** the same page as on the PWA opens in the course's practice layer with Telegram's signed transport, the hubs open under their skeleton, an exercise or a session start shows the panda from 300 ms, and a limit opens the shared Pro sheet.

### Requirement: Server-owned reward chest
Every host SHALL open the reward chest through the server; a host SHALL NOT show XP that the server did not award.

#### Scenario: PWA chest not ready
- **WHEN** a PWA learner taps a chest that the server has not made ready
- **THEN** the server refuses, no XP is written and no reward overlay is shown.

#### Scenario: PWA chest ready
- **WHEN** a PWA learner opens a ready chest
- **THEN** the XP shown is the value the server awarded once for that milestone.

### Requirement: Ads switched per platform
Admin SHALL switch ads for Telegram, the PWA, Android and Desktop apart, and SHALL show views per platform. Settings saved before the split SHALL keep serving the PWA wherever they served the Mini App. The daily cap SHALL stay account-wide across platforms.

#### Scenario: PWA switched off
- **WHEN** Admin turns ads off for the PWA only
- **THEN** PWA learners get no ad and Telegram learners still get ads under the same cap.

#### Scenario: Older views
- **WHEN** Admin opens the ad statistics
- **THEN** views recorded before the platform column existed are shown as unknown.

### Requirement: Purposeful microinteractions
Press, tab and counter effects SHALL be short, SHALL NOT block input, SHALL NOT change results and SHALL respect reduced motion. Counters SHALL rise only when the server raised the value.

#### Scenario: Reduced motion
- **WHEN** reduced motion is on, or Android animations are off
- **THEN** the new XP or Streak value is shown at once.

#### Scenario: Value did not rise
- **WHEN** the server returns the same or a lower XP value
- **THEN** the counter shows it without counting.
