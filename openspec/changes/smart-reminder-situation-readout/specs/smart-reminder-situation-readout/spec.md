## ADDED Requirements

### Requirement: Smart outcome by message type

Admin SHALL show, for the current UTC month, per Smart copy situation, the delivered attempts, the contacts followed by study within 24 hours and their share, read only from an anonymous monthly aggregate, in UZ/RU/TJ.

#### Scenario: Slipping copy readout

- **WHEN** 8 slipping reminders were delivered this month and 2 were followed by study within 24 hours
- **THEN** the "By message type" table shows the slipping row with 8, 2 and 25%

#### Scenario: Replay

- **WHEN** a capture is replayed
- **THEN** no situation count increases
