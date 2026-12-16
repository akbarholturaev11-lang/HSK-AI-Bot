"""NXT-017: evidence for event-loop stalls; code locations only, never data.

Smart analysis captures time out at COMMIT while their SQL takes tens of
milliseconds and the pool wait is a few milliseconds. Either the database
commit is slow or this process stops running its event loop. An asyncio
heartbeat plus a daemon thread tells the two apart: when the heartbeat is
older than ``stall_after`` seconds, the thread logs the event-loop thread's
current stack once (file, line and function name only: no locals, arguments
or source text), and logs the stall length when the loop runs again. A stack
in the selector means the whole process was paused; a stack in application
code names the blocking call. No stall during a slow commit points at the
database.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
import threading
import time
import traceback

logger = logging.getLogger("app.loop_watchdog")
STALL_AFTER = 1.0       # seconds without a heartbeat before a stall is reported
BEAT = 0.1              # heartbeat and check interval, seconds
MAX_FRAMES = 14         # innermost frames logged for a stall
MAX_REPORTS_PER_HOUR = 30


def _location(filename: str) -> str:
    """Repository-, package- or stdlib-relative path; no absolute host paths."""
    path = filename.replace("\\", "/")
    index = path.rfind("/site-packages/")
    if index >= 0:
        return path[index + len("/site-packages/"):]
    index = path.rfind("/lib/python")
    if index >= 0:
        rest = path[index + len("/lib/python"):]
        return rest.split("/", 1)[1] if "/" in rest else rest
    for marker in ("/app/", "/tests/", "/scripts/", "/alembic/"):
        index = path.rfind(marker)
        if index >= 0:
            return path[index + 1:]
    return os.path.basename(path)


def stack_summary(frame, limit: int = MAX_FRAMES) -> str:
    frames = traceback.extract_stack(frame)[-limit:]
    return " < ".join(f"{_location(f.filename)}:{f.lineno}:{f.name}" for f in reversed(frames))


class LoopWatchdog:
    def __init__(self, *, stall_after: float = STALL_AFTER, beat: float = BEAT,
                 clock=time.monotonic, log: logging.Logger = logger,
                 max_reports_per_hour: int = MAX_REPORTS_PER_HOUR):
        if stall_after <= 0 or beat <= 0 or stall_after <= beat:
            raise ValueError("A positive stall threshold above the beat is required")
        self.stall_after, self.beat, self.clock, self.log = stall_after, beat, clock, log
        self.max_reports_per_hour = max_reports_per_hour
        self._last = clock()
        self._loop_thread_id: int | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._task: asyncio.Task | None = None
        self._stalled_since: float | None = None
        self._reported = False
        self._reports: list[float] = []

    async def _heartbeat(self):
        while True:
            self._last = self.clock()
            await asyncio.sleep(self.beat)

    def _allowed(self, now: float) -> bool:
        self._reports = [at for at in self._reports if now - at < 3600]
        if len(self._reports) >= self.max_reports_per_hour:
            return False
        self._reports.append(now)
        return True

    def check(self) -> None:
        """One watchdog step; the thread calls it every beat (tests call it directly)."""
        now = self.clock()
        lag = now - self._last
        if lag >= self.stall_after and self._stalled_since is None:
            self._stalled_since = self._last
            self._reported = self._allowed(now)
            if not self._reported:
                return
            frame = sys._current_frames().get(self._loop_thread_id) if self._loop_thread_id else None
            stack = stack_summary(frame) if frame is not None else "unavailable"
            self.log.warning("Event loop stalled; lag_ms=%d stack=%s", round(lag * 1000), stack)
        elif lag < self.stall_after and self._stalled_since is not None:
            stalled_ms = round((self._last - self._stalled_since) * 1000)
            self._stalled_since = None
            if self._reported:
                self._reported = False
                self.log.warning("Event loop resumed; stalled_ms=%d", stalled_ms)

    def _watch(self):
        while not self._stop.wait(self.beat):
            try:
                self.check()
            except Exception:  # Diagnostics must never take the process down.
                pass

    def start(self) -> "LoopWatchdog":
        self._loop_thread_id = threading.get_ident()
        self._last = self.clock()
        self._task = asyncio.get_running_loop().create_task(self._heartbeat())
        self._thread = threading.Thread(target=self._watch, name="loop-watchdog", daemon=True)
        self._thread.start()
        return self

    async def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        if self._thread is not None:
            self._thread.join(timeout=1)
