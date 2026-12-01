"""
backend/api/auth.py

Per-visitor identity, no sign-in (finding F6). The browser creates a random UUID v4
once, keeps it in localStorage (frontend/lib/visitor.ts) and sends it as the
`X-Visitor-Id` header; every conversation query is already filtered by it.

The id is a bearer secret: whoever holds it can read that visitor's
conversations. So it is never logged (use `visitor_tag`), and only random v4
ids are accepted, which keeps the shared dev user unreachable from outside.

Rate limits are per IP (api/limits.py), not per visitor: a new id is free.
"""

from __future__ import annotations

import hashlib
import uuid

from fastapi import Depends, Header

from api.config import Settings, get_settings
from api.errors import ApiError

# Requests without a visitor id map to this user in dev only (curl, scripts).
DEV_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


async def get_current_user(
    x_visitor_id: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> uuid.UUID:
    if x_visitor_id is None:
        if settings.is_dev:
            return DEV_USER_ID
        raise ApiError(400, "missing_visitor_id", "Missing visitor ID. Please reload the page.")
    try:
        visitor = uuid.UUID(x_visitor_id)
    except ValueError:
        visitor = None
    if visitor is None or visitor.version != 4 or str(visitor) != x_visitor_id.lower():
        raise ApiError(400, "invalid_visitor_id", "Invalid visitor ID. Please reload the page.")
    return visitor


def visitor_tag(user_id: uuid.UUID) -> str:
    """Short, stable, non-reversible label for logs (the id itself is a secret)."""
    return hashlib.sha256(str(user_id).encode()).hexdigest()[:8]
