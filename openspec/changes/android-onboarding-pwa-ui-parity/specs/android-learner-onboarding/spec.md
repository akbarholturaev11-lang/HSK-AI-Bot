# Native Li onboarding

## Purpose

Keep Android first-time study setup aligned with the live PWA Li journey while retaining native account and access safety.

## ADDED Requirements

### Requirement: Follow the applicable PWA scene order
Enabled native Li onboarding SHALL follow account choice, hello, introduction, course version, level, goals, daily time, focus, ready, habit, streak target and final provider signup. The five-question indicator SHALL appear only on version through focus.

#### Scenario: First-time learner
- **WHEN** a guest selects first-time entry
- **THEN** the scenes follow the stated order, using canonical Li copy and artwork, without a separate signup-CTA screen or an iPhone installation step.

### Requirement: Keep metadata revalidation in the background
Existing entry metadata SHALL render the choices immediately. One deduplicated background revalidation SHALL NOT insert loading scenes or imply that a lesson is being downloaded. Ready SHALL advance directly to habit without another metadata request. Final authenticated save SHALL retain server-side rollout, account and access validation.

#### Scenario: Slow or failed background metadata
- **WHEN** metadata revalidation is pending or fails during the study choices
- **THEN** local choices and Ready → Habit remain usable, late responses cannot advance a screen after Back, and the final authenticated save still validates current rollout, account and access.

### Requirement: Require deliberate study choices
Level, goals, time, focus and streak SHALL begin unselected for a fresh learner. Choices SHALL retain their order and state during Back, permit clearing all multi-goals and prevent continuation until the required current choice exists.

#### Scenario: Revisiting a choice
- **WHEN** a learner selects options, goes back and changes course version
- **THEN** prior compatible choices persist, level is cleared on version change, and no fabricated selection is submitted.

### Requirement: Retain verified account and trial outcomes
Native signup SHALL retain its original proof and one-use guest-draft ownership. After a confirmed save, eligible learners SHALL see the existing PWA goal-aware trial sequence. Active trial success SHALL require server active state and expiry; unknown status SHALL allow retry and retain native system Back. Per the owner's explicit instruction, the new onboarding SHALL NOT show a Later/Keyinroq button in any scene or state. Flag-off onboarding and Play restrictions SHALL remain unchanged.

#### Scenario: Unknown or failed activation
- **WHEN** trial status or activation fails
- **THEN** no success is claimed, no local access is granted, and a real retry and native system Back remain available without a Later button.

### Requirement: Remain usable across Android layouts
The flow SHALL support UZ/RU/TJ, native safe insets, 48 dp targets, system Back, reduced motion and scrollable large text, with one primary action and no footer overlap. Final signup SHALL center its bounded content column in both tablet orientations, matching the other onboarding screens.

#### Scenario: Short screen or enlarged text
- **WHEN** choices or trial content exceed the viewport
- **THEN** all essential content and the fixed primary action remain reachable without clipping or overlapping.
