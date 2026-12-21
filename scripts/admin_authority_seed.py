"""Owner-operated one-time Admin PWA bootstrap. Dry-run unless explicitly applied."""

import argparse
import asyncio
from datetime import datetime, timezone
from getpass import getpass
import sys

from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.db.models.admin_pwa_authority import AdminPwaAuthority
from app.db.models.user import User


class SeedRefused(RuntimeError):
    """A fixed, non-identifying explanation for refusing the seed."""


def _positive(value, maximum):
    return type(value) is int and 0 < value <= maximum


def _only_configured_owner(admin_ids):
    ids = tuple(admin_ids)
    if not ids or any(not _positive(value, 2**63 - 1) for value in ids):
        raise SeedRefused("The configured legacy Admin allowlist is invalid.")
    distinct = set(ids)
    if len(distinct) != 1:
        raise SeedRefused("The configured legacy Admin allowlist does not identify one owner.")
    return next(iter(distinct))


async def seed_owner_authority(
    db, *, user_id: int, admin_ids, apply: bool = False, verified_telegram_id: int | None = None,
) -> str:
    """Check the canonical owner and optionally create the sole initial grant.

    This is not an application route, a regrant flow, or an enrollment.
    Callers cannot replace the operator's independent identity confirmation
    with the user ID, a passkey, a learner locale, or a claimed account name.
    """
    if not _positive(user_id, 2**31 - 1):
        raise SeedRefused("A valid canonical account ID is required.")
    legacy_owner = _only_configured_owner(admin_ids)
    if apply and (not _positive(verified_telegram_id, 2**63 - 1) or verified_telegram_id != legacy_owner):
        raise SeedRefused("The independently verified Telegram identity does not match the configured owner.")

    async with db.begin():
        postgres = db.get_bind().dialect.name == "postgresql"
        if postgres:
            if apply:
                await db.execute(text("SET LOCAL lock_timeout = '5000'"))
            else:
                await db.execute(text("SET TRANSACTION READ ONLY"))

        query = select(User.id, User.telegram_id, User.status).where(User.id == user_id)
        if apply:
            query = query.with_for_update()
        user = (await db.execute(query)).one_or_none()
        if (user is None or user.telegram_id != legacy_owner
                or str(user.status or "").strip().lower() == "blocked"):
            raise SeedRefused("The selected account is not the verified, unblocked legacy owner.")
        if apply and postgres:
            # Serialize the empty-table seed after the canonical User lock,
            # matching the User -> authority order of passkey/session checks.
            await db.execute(text("LOCK TABLE admin_pwa_authorities IN SHARE ROW EXCLUSIVE MODE"))

        grants = (await db.execute(select(
            AdminPwaAuthority.user_id, AdminPwaAuthority.role, AdminPwaAuthority.revoked_at,
        ).limit(2))).all()
        if grants:
            if (len(grants) == 1 and grants[0].user_id == user.id
                    and grants[0].role == "owner" and grants[0].revoked_at is None):
                return "already_active"
            raise SeedRefused("Existing authority history cannot be changed by the initial seed.")
        if not apply:
            return "would_seed"

        db.add(AdminPwaAuthority(
            user_id=user.id, role="owner", granted_by_user_id=user.id,
            granted_at=datetime.now(timezone.utc),
        ))
    return "seeded"


async def _operate(*, user_id: int, apply: bool, verified_telegram_id: int | None) -> str:
    # Do not open a connection for --help or an invalid/declined invocation.
    from app.config import settings

    configured = set(settings.model_fields_set)
    if not {"ADMIN_IDS", "DATABASE_URL"}.issubset(configured):
        raise SeedRefused("Configure the database and legacy Admin allowlist explicitly before using this tool.")
    try:
        ids = settings.admin_id_list
    except (TypeError, ValueError):
        raise SeedRefused("The configured legacy Admin allowlist is invalid.") from None
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    try:
        if apply and engine.dialect.name != "postgresql":
            raise SeedRefused("The operator's apply mode requires the configured PostgreSQL instance.")
        async with async_sessionmaker(engine, expire_on_commit=False)() as db:
            return await seed_owner_authority(
                db, user_id=user_id, admin_ids=ids, apply=apply, verified_telegram_id=verified_telegram_id,
            )
    finally:
        await engine.dispose()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check the sole initial Admin PWA owner grant (dry-run by default).")
    parser.add_argument("--user-id", type=int, required=True, help="existing canonical account ID")
    parser.add_argument("--apply", action="store_true", help="perform the initial grant as the verified owner")
    args = parser.parse_args(argv)
    if not _positive(args.user_id, 2**31 - 1):
        parser.error("a valid canonical account ID is required")

    verified_telegram_id = None
    if args.apply:
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            parser.error("--apply must be run by the owner in an interactive terminal")
        try:
            verified_telegram_id = int(getpass("Confirm the independently verified owner Telegram ID: ").strip())
        except (EOFError, KeyboardInterrupt, ValueError):
            print("Owner verification cancelled. No change.", file=sys.stderr)
            return 1
        if not _positive(verified_telegram_id, 2**63 - 1):
            print("Owner verification not accepted. No change.", file=sys.stderr)
            return 1
    try:
        result = asyncio.run(_operate(
            user_id=args.user_id, apply=args.apply, verified_telegram_id=verified_telegram_id,
        ))
    except SeedRefused as error:
        print(str(error), file=sys.stderr)
        return 1
    except (SQLAlchemyError, OSError, ValueError):
        print("The authority check did not complete. Verify the configured database and migration.", file=sys.stderr)
        return 1

    print({
        "would_seed": "Dry run: would create the initial verified owner grant. No change.",
        "already_active": "The initial owner grant is already active. No change.",
        "seeded": "Initial verified owner grant saved. No passkey was enrolled.",
    }[result])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
