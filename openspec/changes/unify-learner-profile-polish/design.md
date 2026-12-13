## Context
Baseline 58922b987. Android already saves name/avatar, Web already renders the course map fields, and the PWA settings sheet already edits them. Learning Loop eligibility remains server-owned.
## Goals / Non-Goals
Unify the selected surfaces. Keep checkout and capability-gated Telegram/PWA behaviour, existing achievements, protected back gestures and Desktop compatibility. Neither account linking nor retries in learning sessions are redesigned.
## Decisions
- Reuse the existing profile row and preset allowlist. Telegram uses signed init data; PWA keeps same-origin cookie/CSRF; Android keeps bearer authentication.
- Keep the existing carousel and Learning Loop component; no duplicate entitlement fetch, persistent client storage or request per preset.
- Reuse existing motion/accessibility behavior. Do not replace the startup audio/haptic sequence or block first paint.
## Risks / Trade-offs
Keep the paid state authoritative, keep changes within the profile/hub surfaces, and use rollback by reverting this branch. No analytics event or monitoring schema changes. Map the Telegram save to the existing app_shell server diagnostics; body, name and avatar choices are not diagnostic payloads.
