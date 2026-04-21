"""SQLite database models and helpers."""

import sqlite3
import os
import time
import bcrypt
from config import DATABASE


def get_db():
    """Get a database connection."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Initialize database tables."""
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            created_at REAL NOT NULL,
            last_login REAL
        );

        CREATE TABLE IF NOT EXISTS credentials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_name TEXT NOT NULL,
            username TEXT NOT NULL,
            encrypted_password TEXT NOT NULL,
            encrypted_notes TEXT,
            category TEXT DEFAULT 'General',
            created_by INTEGER NOT NULL,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL,
            FOREIGN KEY (created_by) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS credential_access (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            credential_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            can_edit INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (credential_id) REFERENCES credentials(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username TEXT NOT NULL,
            action TEXT NOT NULL,
            target TEXT,
            timestamp REAL NOT NULL,
            ip_address TEXT
        );
    """)
    conn.commit()
    conn.close()


# ── User helpers ──────────────────────────────────────────────

def create_user(username: str, password: str, role: str = "user") -> int:
    """Create a new user. Returns user id."""
    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
        (username, pw_hash, role, time.time()),
    )
    conn.commit()
    uid = cur.lastrowid
    conn.close()
    return uid


def verify_user(username: str, password: str):
    """Verify credentials. Returns user row or None."""
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    if user and bcrypt.checkpw(password.encode(), user["password_hash"].encode()):
        return user
    return None


def get_user(user_id: int):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return user


def list_users():
    conn = get_db()
    users = conn.execute("SELECT id, username, role, created_at, last_login FROM users ORDER BY username").fetchall()
    conn.close()
    return users


def delete_user(user_id: int):
    conn = get_db()
    conn.execute("DELETE FROM credential_access WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()


def update_user_login(user_id: int):
    conn = get_db()
    conn.execute("UPDATE users SET last_login = ? WHERE id = ?", (time.time(), user_id))
    conn.commit()
    conn.close()


# ── Credential helpers ────────────────────────────────────────

def add_credential(service_name, username, enc_password, enc_notes, category, created_by):
    now = time.time()
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO credentials (service_name, username, encrypted_password, encrypted_notes, category, created_by, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
        (service_name, username, enc_password, enc_notes, category, created_by, now, now),
    )
    cred_id = cur.lastrowid
    # Grant creator edit access
    conn.execute(
        "INSERT INTO credential_access (credential_id, user_id, can_edit) VALUES (?,?,1)",
        (cred_id, created_by),
    )
    conn.commit()
    conn.close()
    return cred_id


def get_credentials_for_user(user_id: int, role: str):
    """Admins see all; users see only credentials they have access to."""
    conn = get_db()
    if role == "admin":
        rows = conn.execute(
            "SELECT c.*, u.username as creator FROM credentials c JOIN users u ON c.created_by = u.id ORDER BY c.service_name"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT c.*, u.username as creator FROM credentials c "
            "JOIN credential_access ca ON ca.credential_id = c.id "
            "JOIN users u ON c.created_by = u.id "
            "WHERE ca.user_id = ? ORDER BY c.service_name",
            (user_id,),
        ).fetchall()
    conn.close()
    return rows


def get_credential(cred_id: int):
    conn = get_db()
    row = conn.execute("SELECT * FROM credentials WHERE id = ?", (cred_id,)).fetchone()
    conn.close()
    return row


def update_credential(cred_id, service_name, username, enc_password, enc_notes, category):
    conn = get_db()
    conn.execute(
        "UPDATE credentials SET service_name=?, username=?, encrypted_password=?, encrypted_notes=?, category=?, updated_at=? WHERE id=?",
        (service_name, username, enc_password, enc_notes, category, time.time(), cred_id),
    )
    conn.commit()
    conn.close()


def delete_credential(cred_id: int):
    conn = get_db()
    conn.execute("DELETE FROM credentials WHERE id = ?", (cred_id,))
    conn.commit()
    conn.close()


def can_user_edit(user_id: int, cred_id: int, role: str) -> bool:
    if role == "admin":
        return True
    conn = get_db()
    row = conn.execute(
        "SELECT can_edit FROM credential_access WHERE credential_id = ? AND user_id = ?",
        (cred_id, user_id),
    ).fetchone()
    conn.close()
    return row is not None and row["can_edit"] == 1


def grant_access(cred_id: int, user_id: int, can_edit: int = 0):
    conn = get_db()
    conn.execute(
        "INSERT OR REPLACE INTO credential_access (credential_id, user_id, can_edit) VALUES (?,?,?)",
        (cred_id, user_id, can_edit),
    )
    conn.commit()
    conn.close()


def revoke_access(cred_id: int, user_id: int):
    conn = get_db()
    conn.execute(
        "DELETE FROM credential_access WHERE credential_id = ? AND user_id = ?",
        (cred_id, user_id),
    )
    conn.commit()
    conn.close()


# ── Audit helpers ─────────────────────────────────────────────

def log_audit(user_id, username, action, target=None, ip_address=None):
    conn = get_db()
    conn.execute(
        "INSERT INTO audit_log (user_id, username, action, target, timestamp, ip_address) VALUES (?,?,?,?,?,?)",
        (user_id, username, action, target, time.time(), ip_address),
    )
    conn.commit()
    conn.close()


def get_audit_log(limit=200):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM audit_log ORDER BY timestamp DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return rows
