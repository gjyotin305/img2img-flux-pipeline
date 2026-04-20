import sqlite3
import os
import datetime
import jwt
from pathlib import Path

DB_PATH = Path(os.getenv("DB_PATH", "./data/users.db"))
_JWT_SECRET = os.getenv("JWT_SECRET", "change-me-in-production")
_JWT_ALGORITHM = "HS256"
_JWT_EXPIRY_HOURS = 24


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT    UNIQUE NOT NULL,
            password TEXT    NOT NULL
        )
    """)
    conn.commit()
    return conn


def signup(username: str, password: str) -> None:
    try:
        with _conn() as conn:
            conn.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (username, password),
            )
    except sqlite3.IntegrityError:
        raise ValueError("Username already exists.")


def login(username: str, password: str) -> str:
    with _conn() as conn:
        row = conn.execute(
            "SELECT password FROM users WHERE username = ?", (username,)
        ).fetchone()
    if not row or row[0] != password:
        raise ValueError("Invalid username or password.")
    payload = {
        "sub": username,
        "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=_JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, _JWT_SECRET, algorithm=_JWT_ALGORITHM)


def logout(_token: str) -> None:
    # JWT is stateless; logout is handled client-side by discarding the token.
    pass


def get_user(token: str) -> str | None:
    try:
        payload = jwt.decode(token, _JWT_SECRET, algorithms=[_JWT_ALGORITHM])
        return payload.get("sub")
    except jwt.PyJWTError:
        return None
