# Spec Delta

## Purpose

A free way for any learner to win back a streak that broke, by studying a few lessons within a few days. The server decides every number. The Pro instant repair stays unchanged.

## ADDED Requirements

### Requirement: A broken streak opens one earnback

When an award breaks a streak of at least `EARNBACK_MIN_STREAK` days (default 3, decision D1) that freezes could not cover, the server SHALL open one earnback. It records the lost length, the break day, a deadline `EARNBACK_DAYS` local days later (default 3), the lessons needed `EARNBACK_LESSONS` (default 3) and the lessons done, starting at 1. A new break SHALL replace an open one.

#### Scenario: A 12-day streak breaks

- **WHEN** a learner with a 12-day streak and no freezes misses two days and completes a lesson
- **THEN** the streak shows 1
- **AND** an earnback is open with lost streak 12, needed 3, done 1, and a deadline 3 local days after the break day

#### Scenario: Too short to earn back

- **WHEN** a 2-day streak breaks
- **THEN** no earnback opens

#### Scenario: Freezes covered the gap

- **WHEN** the reserve covers every missed day
- **THEN** the streak continues and no earnback opens

### Requirement: Earnback has a server switch

When the server setting `COURSE_STREAK_EARNBACK_ENABLED` is off, no earnback SHALL open, open ones SHALL be ignored, and the streak SHALL behave exactly as before this change.

#### Scenario: Switch off

- **WHEN** the switch is off and a 12-day streak breaks
- **THEN** no earnback opens and the course progress returns `streak_earnback` as `null`

### Requirement: Completing the earnback restores the streak

Every completed lesson before the deadline SHALL add one to the earnback's lessons done. When the done count reaches the needed count, the server SHALL:

- set the streak to the lost length plus the streak days studied since the break;
- update the longest streak if exceeded;
- close the earnback;
- plan a once-only `earnback-done:<break day>` moment.

Only lessons SHALL count; practice and voice SHALL not.

#### Scenario: Third lesson on day two

- **WHEN** the learner with the open 12-day earnback completes the third lesson on the second study day
- **THEN** the streak becomes 14 (12 + 2 study days) and the moment shows the restored count

#### Scenario: Deadline passes

- **WHEN** the deadline ends with 2 of 3 lessons done
- **THEN** the earnback closes without change and the current streak continues from its own start

### Requirement: Every client shows the same earnback progress

The course progress and the lesson result SHALL return the open earnback as:

- `streak_earnback` `{lost, done, need, until}`;
- or `null` when none is open.

The daily streak moment and the course home SHALL show its progress and the days left. They SHALL do so in the same way on the Telegram Mini App, the iPhone PWA and Android, with short UZ, RU and TJ copy. Older clients that ignore the field SHALL keep working.

#### Scenario: Progress after the second lesson

- **WHEN** the learner completes the second earnback lesson
- **THEN** the daily streak moment shows «2/3» toward 12 days and the days left

### Requirement: The Pro repair is unchanged

The Pro instant repair SHALL keep its rules: one per calendar month, within 48 hours. A learner with an open earnback who uses the Pro repair SHALL have the earnback closed. The streak SHALL not be restored twice.

#### Scenario: Pro repairs during an earnback

- **WHEN** a Pro learner with an open earnback uses the repair
- **THEN** the streak is restored once by the repair and the earnback closes
