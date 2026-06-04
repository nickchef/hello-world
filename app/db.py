"""SQLite 持久层：设置、节点、登录失败计数、封禁列表。

节点数量很少，所以直接用标准库 sqlite3，不引入 ORM，保持轻量。
"""
import os
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone

from . import config

_init_lock = threading.Lock()
_initialized = False

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS nodes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    uri        TEXT NOT NULL,
    enabled    INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ip_attempts (
    ip           TEXT PRIMARY KEY,
    fails        INTEGER NOT NULL DEFAULT 0,
    last_fail_at TEXT
);

CREATE TABLE IF NOT EXISTS ip_bans (
    ip        TEXT PRIMARY KEY,
    banned_at TEXT NOT NULL,
    reason    TEXT
);
"""


def _now():
    return datetime.now(timezone.utc).isoformat()


def _connect():
    conn = sqlite3.connect(config.DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


@contextmanager
def get_conn():
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    global _initialized
    with _init_lock:
        if _initialized:
            return
        directory = os.path.dirname(config.DB_PATH)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with get_conn() as conn:
            conn.executescript(SCHEMA)
        _initialized = True


# ---------------- settings ----------------
def get_setting(key):
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None


def set_setting(key, value):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )


def get_secret():
    """会话签名密钥：优先用环境变量，否则生成一次并持久化（重启后会话不失效）。"""
    if config.SECRET_KEY:
        return config.SECRET_KEY
    val = get_setting("secret_key")
    if not val:
        val = secrets.token_hex(32)
        set_setting("secret_key", val)
    return val


def get_sub_token():
    val = get_setting("sub_token")
    if not val:
        val = secrets.token_urlsafe(24)
        set_setting("sub_token", val)
    return val


def regenerate_sub_token():
    val = secrets.token_urlsafe(24)
    set_setting("sub_token", val)
    return val


# ---------------- nodes ----------------
def _row_to_node(row):
    node = dict(row)
    node["enabled"] = bool(node["enabled"])
    return node


def list_nodes(only_enabled=False):
    with get_conn() as conn:
        query = "SELECT id, name, uri, enabled, sort_order, created_at FROM nodes"
        if only_enabled:
            query += " WHERE enabled=1"
        query += " ORDER BY sort_order ASC, id ASC"
        return [_row_to_node(r) for r in conn.execute(query).fetchall()]


def add_node(name, uri, enabled=True):
    with get_conn() as conn:
        row = conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 AS so FROM nodes").fetchone()
        conn.execute(
            "INSERT INTO nodes(name, uri, enabled, sort_order, created_at) VALUES(?, ?, ?, ?, ?)",
            (name, uri, 1 if enabled else 0, row["so"], _now()),
        )


def update_node(node_id, name=None, enabled=None):
    with get_conn() as conn:
        if name is not None:
            conn.execute("UPDATE nodes SET name=? WHERE id=?", (name, node_id))
        if enabled is not None:
            conn.execute("UPDATE nodes SET enabled=? WHERE id=?", (1 if enabled else 0, node_id))


def delete_node(node_id):
    with get_conn() as conn:
        conn.execute("DELETE FROM nodes WHERE id=?", (node_id,))


# ---------------- fail2ban tables ----------------
def get_attempt(ip):
    with get_conn() as conn:
        row = conn.execute("SELECT fails FROM ip_attempts WHERE ip=?", (ip,)).fetchone()
        return row["fails"] if row else 0


def bump_attempt(ip):
    with get_conn() as conn:
        row = conn.execute("SELECT fails FROM ip_attempts WHERE ip=?", (ip,)).fetchone()
        fails = (row["fails"] if row else 0) + 1
        if row:
            conn.execute("UPDATE ip_attempts SET fails=?, last_fail_at=? WHERE ip=?", (fails, _now(), ip))
        else:
            conn.execute("INSERT INTO ip_attempts(ip, fails, last_fail_at) VALUES(?, ?, ?)", (ip, fails, _now()))
        return fails


def clear_attempt(ip):
    with get_conn() as conn:
        conn.execute("DELETE FROM ip_attempts WHERE ip=?", (ip,))


def add_ban(ip, reason):
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO ip_bans(ip, banned_at, reason) VALUES(?, ?, ?)",
            (ip, _now(), reason),
        )


def remove_ban(ip):
    with get_conn() as conn:
        conn.execute("DELETE FROM ip_bans WHERE ip=?", (ip,))
        conn.execute("DELETE FROM ip_attempts WHERE ip=?", (ip,))


def list_bans():
    with get_conn() as conn:
        rows = conn.execute("SELECT ip, banned_at, reason FROM ip_bans ORDER BY banned_at DESC").fetchall()
        return [dict(r) for r in rows]


def all_banned_ips():
    with get_conn() as conn:
        return [r["ip"] for r in conn.execute("SELECT ip FROM ip_bans").fetchall()]
