# Spec Delta

## Purpose

One tab, Trenirovka, holds everything a learner does to practise: the AI Voice call and all practice tools.

## ADDED Requirements

### Requirement: One tab for all practice

Trenirovka SHALL be the centre tab and SHALL show the AI voice call first, then the dictionary and the HSK test, then recognition, pronunciation and mistakes, with what waits today beside the last three. Every card SHALL carry a sign of its own, and all cards SHALL fit without scrolling on a 320×568 screen. A number SHALL come from the learner's own records; without one the card shows none. Every tool SHALL behave, count its limit and save its result as before the move.

#### Scenario: A practice result after the move

- **WHEN** a learner finishes a pronunciation drill opened from Trenirovka
- **THEN** its result, limit and review schedule are the same as when it was opened from Practice

#### Scenario: Nothing waits

- **WHEN** no word is due and no mistake is open
- **THEN** the cards show no number and still open

### Requirement: Old places lead to Trenirovka

Every link, push, reminder, widget and in-app button that led to Practice or AI Voice SHALL open Trenirovka, or the tool it names. Leaving a tool SHALL return to Trenirovka.

#### Scenario: An old push

- **WHEN** a learner taps a reminder that was sent before the change and names Practice
- **THEN** Trenirovka opens at the tools

### Requirement: A closed tool does not close the tab

When HSK 3.0 access or the network is missing, only the tools that need it SHALL be closed.

#### Scenario: HSK 3.0 without access

- **WHEN** a learner on the HSK 3.0 track without access opens Trenirovka
- **THEN** the AI Voice call is available as today and the closed tools explain the way to open them

#### Scenario: Android without a network

- **WHEN** the phone is offline
- **THEN** the tools that work offline today still open, and only the call says it needs a network

### Requirement: Closed means unchanged

While the switch is closed for an account, every client SHALL show today's tabs and pages. New places SHALL carry the «Yangi» label when they open.

#### Scenario: The switch is closed again

- **WHEN** the switch is closed after a learner used the new tabs
- **THEN** the next course opening shows the old tabs, and nothing the learner did is lost
