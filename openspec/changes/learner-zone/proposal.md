# Proposal

## Why

Many phones in Tajikistan and Uzbekistan keep a foreign time zone while the clock was moved by hand to the local time: Moscow is chosen, the screen shows Tashkent. The first step of X9 (`streak-countdown`) made the widgets and Smart independent of a wrong clock, but such a phone still tells the server a wrong zone. The learner's day then ends two hours late, the reminder comes at another hour than chosen, and the last-hour clock counts to a foreign midnight.

The owner asked on 2026-12-24 for this second step to be made for the server, Smart and the widgets together, with tests of its own.

## What Changes

- A client sends the phone's own clock beside its own zone offset. The server compares it with its own time.
- When the clock is wrong by more than 45 minutes and stands within 10 minutes of whole hours, those hours are what the zone is wrong by. The server keeps the corrected offset and names the zone in the course map.
- The clients follow that name: Smart's zone, the study time, the widgets, the reminder card, the quests' clocks. They never apply the rule themselves.
- The phone and the widget compare zones by the time on the clock, not by name, so an account saved as `Asia/Tashkent` works on a phone set to `Asia/Dushanbe`.
- A switch, closed by default.

## Capabilities

### New Capabilities

- `learner-zone`: which zone a learner's day is counted in when the phone's own is wrong.

### Modified Capabilities

None in a synced spec.

## Impact

- Backend: `learner_zone.py`, the eleven places that keep a phone's offset, one optional field `learner_zone` in the course map, one setting. No migration, no new text.
- Clients: Telegram Mini App, PWA and Android. Desktop is frozen and keeps sending its own zone.
- Rollback: close the switch. The next map brings the phone's own zone back.
