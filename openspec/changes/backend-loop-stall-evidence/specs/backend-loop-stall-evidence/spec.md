## ADDED Requirements

### Requirement: Event-loop stalls are logged with code locations only

The backend SHALL log an event-loop stall longer than one second once, with the event-loop thread's stack as relative file, line and function names, and SHALL log the stall length when the loop runs again. It SHALL NOT log local variables, arguments or source text, and SHALL report at most 30 stalls per hour.

#### Scenario: Synchronous call on the event loop

- **WHEN** a synchronous call blocks the event loop for more than one second
- **THEN** one `Event loop stalled` line names that call's file, line and function, and one `Event loop resumed` line gives the stall length

#### Scenario: Responsive loop

- **WHEN** the event loop keeps running
- **THEN** nothing is logged
