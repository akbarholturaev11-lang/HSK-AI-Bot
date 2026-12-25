# Spec Delta

## Purpose

A learner keeps the words they want, finds them in the dictionary and has them on every device of the account.

## ADDED Requirements

### Requirement: Saved words belong to the account

A word saved on one client SHALL be saved for the account and SHALL appear on its other clients. Saving twice SHALL keep one entry. Another account on the same device SHALL NOT see it. Deleting the account SHALL delete the words.

#### Scenario: Two devices

- **WHEN** a learner saves a word in the feed on Android and opens the dictionary in the PWA
- **THEN** the word is under «Saved»

#### Scenario: Another account

- **WHEN** a second account signs in on the same phone
- **THEN** the first account's saved words are not shown

### Requirement: A saved word can be found

The dictionary SHALL have a «Saved» filter over HSK 2.0 and 3.0 words, with an empty state that says how to save one. The number of saved words per account SHALL be limited, and reaching the limit SHALL be said and not fail silently.

#### Scenario: Nothing saved yet

- **WHEN** a learner opens «Saved» without words
- **THEN** the page explains how to save a word

### Requirement: Saving does not teach by itself

Saving or removing a word SHALL NOT change its review schedule, XP or the Mistakes section.

#### Scenario: Save during a part

- **WHEN** a learner saves a word and answers nothing about it
- **THEN** its review schedule does not change
