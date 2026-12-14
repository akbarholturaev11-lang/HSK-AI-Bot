# Design

## How the evidence decides the fix

| Seen at a capture timeout | Meaning | Next step |
|---|---|---|
| `Event loop stalled` with application or library frames | Synchronous work blocks the loop | Move that call off the loop (`asyncio.to_thread` / async API), then compare timeouts over 72 h |
| `Event loop stalled` with the selector (`select`/`epoll`) on top | The whole process was paused (host or container) | Platform issue: report it with timestamps; treat Smart captures as retryable (already reconciled every 6 h) |
| No stall within the timeout window | The COMMIT itself was slow on the database | Owner decision to enable `track_wal_io_timing` / `log_min_duration_statement` for a bounded period |

## Decisions

- **A thread is needed.** A blocked loop cannot report itself. The thread reads only `sys._current_frames()` for the loop thread and formats `traceback.extract_stack` without `line` text.
- **Thresholds.** The threshold is 1 s, half of the 2 s capture timeout and well above normal scheduling jitter. Reports are capped at 30 per hour.
- **Paths are relative** (`app/...`, `sqlalchemy/...`, `asyncio/...`), so host paths never appear in logs.

## Risks / Trade-offs

- [GIL-heavy work in another thread can also delay the loop] → the stack then shows the loop thread waiting; the stall length still correlates with the timeout.
- [Overhead] → two timers at 100 ms; negligible beside 0.03 vCPU average use.
