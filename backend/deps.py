"""Shared FastAPI dependencies."""

from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .database import get_connection
from .security import iso, token_fingerprint, utc_now

bearer_scheme = HTTPBearer(auto_error=False)

_UNAUTHORISED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Your session has expired. Please sign in again.",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    if credentials is None or not credentials.credentials:
        raise _UNAUTHORISED

    fingerprint = token_fingerprint(credentials.credentials)
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT u.id, u.name, u.email, u.created_at, s.expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (fingerprint,),
        ).fetchone()

    if row is None:
        raise _UNAUTHORISED
    if row["expires_at"] <= iso(utc_now()):
        raise _UNAUTHORISED
    return {"id": row["id"], "name": row["name"], "email": row["email"], "created_at": row["created_at"]}
