"""Private phase timing for optional Smart analytics worker transactions."""
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import perf_counter
from weakref import WeakSet

from sqlalchemy import event
from sqlalchemy.exc import TimeoutError as SQLAlchemyTimeoutError


@dataclass
class AnalysisDiagnostic:
    operation: str
    started_at: float = field(default_factory=perf_counter)
    phase: str = "starting"
    pool_wait_ms: float = 0
    sql_ms: float = 0
    statements: int = 0
    sqlstate: str | None = None
    failure_phase: str | None = None
    pool_timeout: bool = False
    owner_lock_started_at: float | None = None
    owner_lock_held_ms: float = 0

    @property
    def elapsed_ms(self):
        return max(0, round((perf_counter() - self.started_at) * 1000))


_CURRENT: ContextVar[AnalysisDiagnostic | None] = ContextVar("smart_analysis_diagnostic", default=None)
_ENGINES: WeakSet = WeakSet()


def _before_cursor_execute(_conn, _cursor, _statement, _parameters, context, _executemany):
    diagnostic = _CURRENT.get()
    if diagnostic is None:
        return
    context._smart_analysis_started_at = perf_counter()
    diagnostic.statements += 1


def _after_cursor_execute(_conn, _cursor, _statement, _parameters, context, _executemany):
    diagnostic = _CURRENT.get()
    started = getattr(context, "_smart_analysis_started_at", None)
    if diagnostic is not None and started is not None:
        diagnostic.sql_ms += max(0, (perf_counter() - started) * 1000)
        context._smart_analysis_started_at = None


def _handle_error(context):
    diagnostic = _CURRENT.get()
    execution = context.execution_context
    started = getattr(execution, "_smart_analysis_started_at", None) if execution is not None else None
    if diagnostic is not None and started is not None:
        diagnostic.sql_ms += max(0, (perf_counter() - started) * 1000)
        execution._smart_analysis_started_at = None
        original = context.original_exception
        sqlstate = getattr(original, "sqlstate", None) or getattr(original, "pgcode", None)
        if sqlstate in {"55P03", "57014"}:
            diagnostic.sqlstate = sqlstate


def _instrument(engine):
    if engine not in _ENGINES:
        event.listen(engine, "before_cursor_execute", _before_cursor_execute)
        event.listen(engine, "after_cursor_execute", _after_cursor_execute)
        event.listen(engine, "handle_error", _handle_error)
        _ENGINES.add(engine)


@contextmanager
def diagnostic_scope(operation):
    """Share one mutable, content-free recorder with a wait_for child task."""
    diagnostic = AnalysisDiagnostic(operation)
    token = _CURRENT.set(diagnostic)
    try:
        yield diagnostic
    finally:
        _CURRENT.reset(token)


def set_phase(phase):
    diagnostic = _CURRENT.get()
    if diagnostic is not None:
        diagnostic.phase = phase


async def checkout(session):
    """Force lazy pool checkout so its wait can be measured separately."""
    diagnostic = _CURRENT.get()
    if diagnostic is None:
        return await session.connection()
    diagnostic.phase = "connection_checkout"
    engine = getattr(session.bind, "sync_engine", None) or session.get_bind()
    _instrument(engine)
    started = perf_counter()
    try:
        return await session.connection()
    except SQLAlchemyTimeoutError:
        diagnostic.pool_timeout = True
        raise
    finally:
        diagnostic.pool_wait_ms += max(0, (perf_counter() - started) * 1000)


def mark_owner_lock_acquired():
    diagnostic = _CURRENT.get()
    if diagnostic is not None and diagnostic.owner_lock_started_at is None:
        diagnostic.owner_lock_started_at = perf_counter()


def _finish_transaction():
    diagnostic = _CURRENT.get()
    if diagnostic is not None and diagnostic.owner_lock_started_at is not None:
        diagnostic.owner_lock_held_ms += max(0, (perf_counter() - diagnostic.owner_lock_started_at) * 1000)
        diagnostic.owner_lock_started_at = None


@asynccontextmanager
async def transaction(session):
    """Begin/commit with explicit phase markers and unchanged rollback rules."""
    await session.begin()
    try:
        await checkout(session)
        yield session
        set_phase("commit")
        await session.commit()
    except BaseException:
        diagnostic = _CURRENT.get()
        if diagnostic is not None:
            diagnostic.failure_phase = diagnostic.phase
        set_phase("rollback")
        try:
            await session.rollback()
        finally:
            _finish_transaction()
        raise
    else:
        _finish_transaction()


def reason_for(diagnostic, fallback):
    if diagnostic.sqlstate == "55P03":
        return "lock_timeout"
    if diagnostic.sqlstate == "57014":
        return "statement_timeout"
    if diagnostic.pool_timeout or (diagnostic.failure_phase == "connection_checkout" and diagnostic.pool_wait_ms > 0):
        return "pool_wait_timeout"
    return fallback


def timing_fields(diagnostic, reason):
    return (f"reason={reason} phase={diagnostic.phase} elapsed_ms={diagnostic.elapsed_ms} "
            f"pool_wait_ms={round(diagnostic.pool_wait_ms)} sql_ms={round(diagnostic.sql_ms)} "
            f"lock_held_ms={round(diagnostic.owner_lock_held_ms)} statements={diagnostic.statements} "
            f"operation={diagnostic.operation} "
            f"failure_phase={diagnostic.failure_phase or 'none'}")


def slow_timing_fields(diagnostic):
    """Return timings only for unusually slow successful optional work."""
    if (diagnostic.elapsed_ms >= 750 or diagnostic.pool_wait_ms >= 100 or
            diagnostic.owner_lock_held_ms >= 500):
        return timing_fields(diagnostic, "slow")
    return None
