import sqlite3
import uuid
import os
from pathlib import Path

DB_PATH = Path(os.getenv("DB_PATH", "/home/b22ai063/img2img-flux-pipeline/data/users.db"))
_sessions: dict[str, str] = {}  # token -> username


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
    token = str(uuid.uuid4())
    _sessions[token] = username
    return token


def logout(token: str) -> None:
    _sessions.pop(token, None)


def get_user(token: str) -> str | None:
    return _sessions.get(token)
