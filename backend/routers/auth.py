"""Registration, login, session inspection and logout."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Response, status

from ..database import get_connection
from ..deps import get_current_user
from ..models import AuthResponse, LoginRequest, RegisterRequest, UserOut
from ..security import (
    hash_password,
    iso,
    new_session_token,
    session_expiry,
    token_fingerprint,
    utc_now,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _issue_session(connection: sqlite3.Connection, user_id: int) -> str:
    token = new_session_token()
    connection.execute(
        "INSERT INTO sessions (user_id, token_hash, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (user_id, token_fingerprint(token), iso(utc_now()), iso(session_expiry())),
    )
    return token


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, response: Response) -> AuthResponse:
    password_hash = hash_password(payload.password)
    with get_connection() as connection:
        existing = connection.execute(
            "SELECT id FROM users WHERE email = ?", (payload.email,)
        ).fetchone()
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )
        cursor = connection.execute(
            "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (payload.name, payload.email, password_hash, iso(utc_now())),
        )
        user_id = int(cursor.lastrowid)
        token = _issue_session(connection, user_id)
        user = connection.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?", (user_id,)
        ).fetchone()

    response.headers["Cache-Control"] = "no-store"
    return AuthResponse(token=token, user=UserOut(**dict(user)))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, response: Response) -> AuthResponse:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, name, email, password_hash, created_at FROM users WHERE email = ?",
            (payload.email,),
        ).fetchone()

        # Compare against a dummy hash when the user is unknown so the response
        # time does not reveal whether an email is registered.
        stored_hash = row["password_hash"] if row else hash_password("placeholder-value-1")
        password_ok = verify_password(payload.password, stored_hash)

        if row is None or not password_ok:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Email or password is incorrect.",
            )

        token = _issue_session(connection, int(row["id"]))
        connection.execute("DELETE FROM sessions WHERE expires_at < ?", (iso(utc_now()),))
        user = {"id": row["id"], "name": row["name"], "email": row["email"], "created_at": row["created_at"]}

    response.headers["Cache-Control"] = "no-store"
    return AuthResponse(token=token, user=UserOut(**user))


@router.get("/me", response_model=UserOut)
def me(current_user: dict = Depends(get_current_user)) -> UserOut:
    return UserOut(**current_user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, current_user: dict = Depends(get_current_user)) -> Response:
    # Remove every session for the caller's account so a copied token cannot be
    # reused after signing out.
    with get_connection() as connection:
        connection.execute("DELETE FROM sessions WHERE user_id = ?", (current_user["id"],))
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
