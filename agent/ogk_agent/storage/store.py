import json
import os
from pathlib import Path
import sqlite3
import sys
import uuid


def _state_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.getenv("LOCALAPPDATA", Path.home()))
    else:
        base = Path(os.getenv("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    path = base / "OpenGuardKids"
    path.mkdir(parents=True, exist_ok=True)
    return path


class AgentStore:
    """Hàng đợi SQLite riêng cho người dùng; thông tin đăng nhập được DPAPI bảo vệ."""

    def __init__(self):
        self.path = _state_dir() / "agent.sqlite3"
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        return connection

    def _initialize(self):
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS queued_events (event_id TEXT PRIMARY KEY, body TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
            db.execute("CREATE INDEX IF NOT EXISTS ix_queued_events_created_at ON queued_events(created_at)")

    def get(self, key: str, default=None):
        with self._connect() as db:
            row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row["value"]) if row else default

    def set(self, key: str, value):
        with self._connect() as db:
            db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value, separators=(",", ":"))))

    def add_event(self, event: dict):
        event_id = event.get("event_id") or str(uuid.uuid4())
        event["event_id"] = event_id
        with self._connect() as db:
            db.execute("INSERT OR IGNORE INTO queued_events(event_id,body) VALUES(?,?)", (event_id, json.dumps(event, separators=(",", ":"))))

    def pending_events(self, limit: int = 200) -> list[dict]:
        with self._connect() as db:
            rows = db.execute("SELECT event_id,body FROM queued_events ORDER BY created_at,event_id LIMIT ?", (limit,)).fetchall()
        return [json.loads(row["body"]) for row in rows]

    def acknowledge_events(self, event_ids: list[str]):
        if not event_ids:
            return
        placeholders = ",".join("?" for _ in event_ids)
        with self._connect() as db:
            db.execute(f"DELETE FROM queued_events WHERE event_id IN ({placeholders})", event_ids)

    def save_credentials(self, credentials: dict):
        if sys.platform != "win32":
            raise RuntimeError("Chỉ Windows DPAPI mới có thể bảo vệ thông tin đăng nhập thiết bị.")
        import win32crypt

        protected = win32crypt.CryptProtectData(
            json.dumps(credentials).encode("utf-8"),
            "OpenGuardKids device credentials",
            None,
            None,
            None,
            0,
        )
        import base64

        self.set("credentials_dpapi", base64.b64encode(protected).decode("ascii"))
        self.set("device_id", credentials["device_id"])

    def credentials(self) -> dict | None:
        protected_value = self.get("credentials_dpapi")
        if not protected_value:
            return None
        if sys.platform != "win32":
            return None
        import base64
        import win32crypt

        _description, raw = win32crypt.CryptUnprotectData(base64.b64decode(protected_value), None, None, None, 0)
        return json.loads(raw.decode("utf-8"))

    def clear_credentials(self):
        with self._connect() as db:
            db.execute("DELETE FROM settings WHERE key IN ('credentials_dpapi','device_id','policy')")
