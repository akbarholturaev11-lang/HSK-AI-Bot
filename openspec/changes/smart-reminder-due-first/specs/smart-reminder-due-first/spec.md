## ADDED Requirements

### Requirement: Due reminders are served first

Each Smart runtime tick SHALL first serve accounts whose planned Telegram or PWA study job is due, oldest first, before the round-robin planning page, and SHALL stop starting account work once its time budget is spent without moving the page cursor.

#### Scenario: Cursor elsewhere

- **WHEN** a Telegram job reaches its personal time while the round-robin page serves other accounts
- **THEN** the job is sent in the same tick

#### Scenario: Budget spent

- **WHEN** the tick's time budget is spent before any account work
- **THEN** no account is started, the page cursor does not move, and the next tick sends the due job
