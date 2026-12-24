# Spec Delta

## Purpose

What a learner sees and hears in a Live AI Voice conversation, how the conversation recovers from trouble, what it may cost, and how the voice model behind it is chosen.

## ADDED Requirements

### Requirement: Words appear with the voice
A Live conversation SHALL show the learner's words while they speak and the partner's words while the partner speaks. It SHALL NOT wait for pinyin, translation or the correction.

#### Scenario: The learner speaks
- **WHEN** the voice model recognises a part of the learner's sentence
- **THEN** the learner's bubble shows it in the chat, and the same bubble settles on the final text

#### Scenario: The check is slow or fails
- **WHEN** the text check of a turn takes long or fails
- **THEN** the words of both speakers are already in the chat and the voice of the next turn is not delayed

#### Scenario: The check is ready
- **WHEN** pinyin, translation or a correction of a turn arrives, even during a later turn
- **THEN** it is added to the bubbles of its own turn, for spoken and typed lines alike, and no bubble is drawn twice

#### Scenario: An older Android app
- **WHEN** an app that does not know the text events takes part in a conversation
- **THEN** it shows each finished turn as it does today

### Requirement: The partner's voice is not cut by noise
The partner's queued speech SHALL be cleared only when the voice model confirms that the learner took the turn.

#### Scenario: A noise in the room
- **WHEN** a loud sound is heard but the model does not confirm a turn
- **THEN** the partner may become quieter for a moment and then finishes the sentence

#### Scenario: The learner interrupts
- **WHEN** the model confirms the learner's turn
- **THEN** the partner falls silent, the words already spoken stay in the chat, and the next reply starts without old sound

### Requirement: An interrupted turn is kept and counted
A turn whose reply was interrupted SHALL be saved with its words and its provider cost, once.

#### Scenario: Interrupted after the partner began
- **WHEN** the learner interrupts a reply that has begun
- **THEN** the turn is in the history and its cost is in the learner's budget

#### Scenario: Nothing was answered
- **WHEN** a turn ends without any reply
- **THEN** it does not use up the daily conversation, and its provider cost is still recorded

### Requirement: Short network loss does not end the conversation
Every client SHALL try to reconnect a dropped Live conversation with its history, clock and cost limit unchanged before it falls back to recorded turns.

#### Scenario: The connection returns
- **WHEN** the network returns during the attempts
- **THEN** the same conversation goes on, and neither the time nor the cost limit starts again

#### Scenario: The connection does not return
- **WHEN** all attempts fail
- **THEN** the learner can go on with recorded turns in the same conversation

### Requirement: The voice model is chosen by the server
The server SHALL choose the voice model per learner from its settings. A client SHALL NOT know or choose it, and no provider key SHALL reach a client.

#### Scenario: A listed learner
- **WHEN** a learner on the Qwen list opens Live
- **THEN** the conversation runs on Qwen under the same access, time and cost limits

#### Scenario: The list is emptied
- **WHEN** the owner empties the list
- **THEN** new conversations run on the previous model without a release

#### Scenario: A model without a price
- **WHEN** the chosen model has no price in the cost table
- **THEN** Live does not open on it
