"""The opaque reference of a learner in a payload that another learner reads."""
from __future__ import annotations

import hashlib
import hmac
from typing import Any


def challenge_ref(telegram_id: Any, secret: str, *, user_id: Any = None) -> str:
    """An opaque stand-in for a learner on someone else's leaderboard.

    A challenge or a friend request needs to name the other person, and the
    leaderboard deliberately does not carry telegram ids. This is derived from
    the id and the server's own secret: it identifies a row without revealing
    who is behind it, and it is only ever resolved against people the caller
    may see, so it cannot be used to reach a stranger.
    """

    try:
        real_telegram_id = int(telegram_id or 0)
        canonical = real_telegram_id <= 0
        identifier = int(user_id or 0) if canonical else real_telegram_id
    except (TypeError, ValueError):
        identifier = 0
    if identifier <= 0 or not secret:
        return ""
    digest = hmac.new(
        str(secret).encode("utf-8"),
        f"challenge:{'user:' if canonical else ''}{identifier}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return digest[:32]
