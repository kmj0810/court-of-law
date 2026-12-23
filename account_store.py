"""SQLite account, session, and request-limit storage."""

from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
import secrets
import sqlite3
import time

from flask import current_app


@contextmanager
def database():
    with closing(sqlite3.connect(current_app.config["ACCOUNT_DB"], timeout=5)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        with db:
            yield db


def initialize():
    Path(current_app.config["ACCOUNT_DB"]).parent.mkdir(parents=True, exist_ok=True)
    with database() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                email TEXT NOT NULL,
                email_verified_at INTEGER,
                courtroom_design TEXT NOT NULL CHECK (courtroom_design IN ('male', 'female'))
            );
            CREATE TABLE IF NOT EXISTS social_identities (
                provider TEXT NOT NULL,
                subject TEXT NOT NULL,
                account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
                PRIMARY KEY (provider, subject)
            );
            CREATE TABLE IF NOT EXISTS login_sessions (
                token_hash TEXT PRIMARY KEY,
                account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
                expires_at INTEGER NOT NULL,
                selected_crime TEXT
            );
            CREATE INDEX IF NOT EXISTS sessions_account ON login_sessions(account_id);
            CREATE TABLE IF NOT EXISTS case_answers (
                account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
                crime TEXT NOT NULL,
                pages TEXT NOT NULL,
                PRIMARY KEY (account_id, crime)
            );
            CREATE TABLE IF NOT EXISTS account_links (
                token_hash TEXT PRIMARY KEY,
                account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
                purpose TEXT NOT NULL CHECK (purpose IN ('verify', 'reset')),
                expires_at INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS links_account ON account_links(account_id, purpose);
            CREATE TABLE IF NOT EXISTS attempt_limits (
                bucket TEXT PRIMARY KEY,
                hits INTEGER NOT NULL,
                expires_at INTEGER NOT NULL
            );
        """)


def account_for(username):
    with database() as db:
        return db.execute("SELECT * FROM accounts WHERE username = ?", (username,)).fetchone()


def create_account(username, password_hash, email, design):
    with database() as db:
        result = db.execute(
            """INSERT INTO accounts (username, password_hash, email, courtroom_design)
               VALUES (?, ?, ?, ?) ON CONFLICT(username) DO NOTHING""",
            (username, password_hash, email, design),
        )
        return result.rowcount == 1


def session_key(token):
    return sha256(token.encode()).hexdigest()


def create_session(account_id, password_hash, previous_token, lifetime):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with database() as db:
        db.execute("DELETE FROM login_sessions WHERE expires_at <= ?", (now,))
        if previous_token:
            db.execute("DELETE FROM login_sessions WHERE token_hash = ?", (session_key(previous_token),))
        result = db.execute(
            """INSERT INTO login_sessions (token_hash, account_id, expires_at)
               SELECT ?, id, ? FROM accounts WHERE id = ? AND password_hash = ?""",
            (session_key(token), now + lifetime, account_id, password_hash),
        )
        return token if result.rowcount == 1 else None


def active_session(token):
    with database() as db:
        return db.execute(
            """SELECT s.token_hash, s.selected_crime, s.account_id, a.username, a.email_verified_at
               FROM login_sessions s JOIN accounts a ON a.id = s.account_id
               WHERE s.token_hash = ? AND s.expires_at > ?""",
            (session_key(token), int(time.time())),
        ).fetchone()


def end_session(token_hash):
    with database() as db:
        db.execute("DELETE FROM login_sessions WHERE token_hash = ?", (token_hash,))


def save_crime(token_hash, crime):
    with database() as db:
        db.execute(
            "UPDATE login_sessions SET selected_crime = ? WHERE token_hash = ? AND expires_at > ?",
            (crime, token_hash, int(time.time())),
        )


def allow_attempt(bucket, limit, window=900):
    now = int(time.time())
    with database() as db:
        db.execute("DELETE FROM attempt_limits WHERE expires_at <= ?", (now,))
        result = db.execute(
            """INSERT INTO attempt_limits VALUES (?, 1, ?)
               ON CONFLICT(bucket) DO UPDATE SET hits = hits + 1
               WHERE hits < ?""",
            (bucket, now + window, limit),
        )
        return result.rowcount == 1


def issue_link(account_id, purpose, lifetime):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with database() as db:
        db.execute("DELETE FROM account_links WHERE expires_at <= ?", (now,))
        db.execute(
            "INSERT INTO account_links VALUES (?, ?, ?, ?)",
            (session_key(token), account_id, purpose, now + lifetime),
        )
    return token


def discard_link(token):
    with database() as db:
        db.execute("DELETE FROM account_links WHERE token_hash = ?", (session_key(token),))


def consume_link(token, purpose, *, password_hash=None):
    now = int(time.time())
    with database() as db:
        match = db.execute(
            """DELETE FROM account_links
               WHERE token_hash = ? AND purpose = ? AND expires_at > ?
               RETURNING account_id""",
            (session_key(token), purpose, now),
        ).fetchone()
        if match is None:
            return False

        account_id = match["account_id"]
        db.execute("DELETE FROM account_links WHERE account_id = ? AND purpose = ?", (account_id, purpose))
        if purpose == "verify":
            db.execute("UPDATE accounts SET email_verified_at = ? WHERE id = ?", (now, account_id))
        else:
            db.execute("UPDATE accounts SET password_hash = ? WHERE id = ?", (password_hash, account_id))
            db.execute("DELETE FROM login_sessions WHERE account_id = ?", (account_id,))
        return True


def google_account(subject):
    with database() as db:
        return find_google_account(db, subject)


def find_google_account(db, subject):
    return db.execute(
        """SELECT a.* FROM social_identities s JOIN accounts a ON a.id = s.account_id
           WHERE s.provider = 'google' AND s.subject = ?""",
        (subject,),
    ).fetchone()


def create_google_account(subject, design):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        existing = find_google_account(db, subject)
        if existing:
            return existing
        result = db.execute(
            """INSERT INTO accounts (username, password_hash, email, courtroom_design)
               VALUES (?, '!', '', ?)""",
            ("google:" + secrets.token_hex(16), design),
        )
        db.execute(
            "INSERT INTO social_identities (provider, subject, account_id) VALUES ('google', ?, ?)",
            (subject, result.lastrowid),
        )
        return find_google_account(db, subject)
