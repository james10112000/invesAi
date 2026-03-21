from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from .utils import compact_json, utc_now


class AlertStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _initialize(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fingerprint TEXT NOT NULL,
                    bucket TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    report_json TEXT NOT NULL,
                    UNIQUE(fingerprint, bucket)
                )
                """
            )
            conn.commit()

    def already_sent(self, fingerprint: str, bucket: str) -> bool:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute("SELECT 1 FROM alerts WHERE fingerprint = ? AND bucket = ?", (fingerprint, bucket)).fetchone()
        return row is not None

    def mark_sent(self, fingerprint: str, bucket: str, report: dict[str, Any]) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO alerts (fingerprint, bucket, created_at, report_json)
                VALUES (?, ?, ?, ?)
                """,
                (fingerprint, bucket, utc_now().isoformat(), compact_json(report)),
            )
            conn.commit()
