# Design

## One rule, on the server

`corrected_offset(offset, phone clock, server clock)` is the owner's formula. With the error `phone - server` in milliseconds:

- up to 45 minutes, or more than 10 minutes away from whole hours: the clock is wrong, the zone stands;
- otherwise `offset + whole hours`, if that is a real whole-hour zone (UTC-12 to UTC+14).

A phone that lost its date gives an impossible zone and is left alone. The rule was checked with 5,000 random moments, zones and errors: midnight was right in every one.

The answer is a fixed `Etc/GMT` zone, the same kind the server already derives for old accounts. Uzbekistan, Tajikistan and Russia have no daylight-saving time.

## Why the clients do not calculate

The first request after an install has no server time to compare with, and three copies of a rule would drift. So a request carries only facts (`tz`, `X-Phone-Clock`), and only a map answers with a zone. The phone keeps the answer together with the zone it was given for: once the learner sets the phone right, its own zone counts at once, without a network.

## Saved Smart zones

A phone replaces the account's zone in two cases only: it is this phone's own zone that proved wrong, or it is a fixed `Etc/GMT` one and the phone now has a real zone. A zone saved from another device is never touched. The Mini App follows the same two cases.

## Opening

An Android build without this change keeps sending the wrong zone. On an account that also uses the Mini App the day would then move back and forth, so the switch opens only after the Android build that carries it is in use.

## What a wrong guess costs

A person who lives by Moscow time and has a clock wrong by exactly two hours is taken for a learner in Tashkent. They see that time on their screen, so the reminder and midnight still agree with what they see.
