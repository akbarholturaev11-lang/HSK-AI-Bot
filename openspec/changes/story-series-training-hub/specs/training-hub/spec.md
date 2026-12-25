# Spec Delta

## Purpose

One tab, Trenirovka, holds everything a learner does to practise: the AI Voice call and all practice tools.

## ADDED Requirements

### Requirement: One tab for all practice

Trenirovka SHALL be the centre tab and SHALL show the AI Voice call first, then the dictionary and the HSK test, then recognition, pronunciation and mistakes, with what waits today beside the last three. Every card SHALL carry a sign of its own, and all cards SHALL fit without scrolling on a 320×568 screen. Every tool SHALL behave, count its limit and save its result as before the move.

#### Scenario: A practice result after the move

- **WHEN** a learner finishes a pronunciation drill opened from Trenirovka
- **THEN** its result, limit and review schedule are the same as when it was opened from Practice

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

### Requirement: The move is explained once

A learner who used the old Practice tab SHALL see one short note about its new place, once per account.

#### Scenario: Second visit

- **WHEN** the note was closed on one device and the learner opens another
- **THEN** it is not shown again
