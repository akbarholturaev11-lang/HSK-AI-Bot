"""Idempotent offline backfill. Caller owns transaction and signing-key access."""
from collections import defaultdict
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import MetaData, Table, select


def backfill_shared_principals(connection, telegram_subject_hash):
    metadata = MetaData()
    tables = {name: Table(name, metadata, autoload_with=connection) for name in (
        "users", "user_identities", "shared_principals", "principal_providers", "principal_conflicts")}
    users, identities, principals, providers, conflicts = (tables[name] for name in tables)
    now = datetime.now(timezone.utc)
    mapping = {row.legacy_user_id: row.id for row in connection.execute(select(principals))}
    candidates = defaultdict(set)
    for user in connection.execute(select(users)):
        if user.id not in mapping:
            pid = str(uuid4())
            connection.execute(principals.insert().values(id=pid, learner_user_id=user.id,
                legacy_user_id=user.id, status="deleted" if user.status == "deleted" else "active",
                revocation_epoch=0, created_at=now))
            mapping[user.id] = pid
        if user.telegram_id is not None:
            candidates[("telegram", telegram_subject_hash(str(user.telegram_id)))].add(user.id)
    for identity in connection.execute(select(identities)):
        if identity.user_id in mapping:
            candidates[(identity.provider, identity.subject_hash)].add(identity.user_id)
    for (provider, subject_hash), owners in candidates.items():
        row = connection.execute(select(providers).where(
            providers.c.provider == provider, providers.c.subject_hash == subject_hash)).first()
        expected = mapping[next(iter(owners))] if len(owners) == 1 else None
        collision = len(owners) != 1 or (row is not None and row.principal_id != expected)
        if collision:
            # Reserve the identity; never pick an arbitrary owner or reassign it.
            if row is not None:
                connection.execute(providers.update().where(providers.c.id == row.id).values(status="quarantined"))
            for uid in owners:
                exists = connection.execute(select(conflicts.c.id).where(
                    conflicts.c.provider == provider, conflicts.c.subject_hash == subject_hash,
                    conflicts.c.legacy_user_id == uid)).first()
                if not exists:
                    connection.execute(conflicts.insert().values(id=str(uuid4()), provider=provider,
                        subject_hash=subject_hash, legacy_user_id=uid, reason="ownership_collision"))
        if row is None:
            connection.execute(providers.insert().values(id=str(uuid4()), provider=provider,
                subject_hash=subject_hash, principal_id=expected,
                status="quarantined" if collision else "active", verified_at=now))
    return {"principals": len(mapping), "provider_candidates": len(candidates)}
