# Spec Delta

## Purpose

One simple screen to choose a plan: the plans, the country and one button.

## ADDED Requirements

### Requirement: The plans screen shows plans, country and one button

The plans screen SHALL show the plan cards at the top and, at the bottom, the country choice directly above the main button. It SHALL NOT carry a line about renewal. Its colours SHALL stay, and the provider SHALL NOT be named.

#### Scenario: The country changes

- **WHEN** the learner selects another country
- **THEN** the plans and prices of that country appear, and the choice stays above the button

#### Scenario: Smallest screen

- **WHEN** the screen is 320 × 568
- **THEN** every plan, the country choice and the button are visible without scrolling

### Requirement: A saving is real

A plan SHALL show a saving only when it follows from the real prices on that screen.

#### Scenario: No saving

- **WHEN** the longer plan costs no less per month
- **THEN** no saving is shown
