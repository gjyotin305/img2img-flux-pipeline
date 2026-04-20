import sqlite3
import uuid
import os
from pathlib import Path

DB_PATH = Path(os.getenv("DB_PATH", "/home/b22ai063/img2img-flux-pipeline/data/users.db"))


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
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            token    TEXT PRIMARY KEY,
            username TEXT NOT NULL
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
        conn.execute("INSERT INTO sessions (token, username) VALUES (?, ?)", (token, username))
    return token


def logout(token: str) -> None:
    with _conn() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))


def get_user(token: str) -> str | None:
    with _conn() as conn:
        row = conn.execute(
            "SELECT username FROM sessions WHERE token = ?", (token,)
        ).fetchone()
    return row[0] if row else None
