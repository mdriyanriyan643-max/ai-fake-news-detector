"""SQLite persistence for analysis history and audit traces."""

from __future__ import annotations

import contextlib
import json
import sqlite3
import tempfile
from pathlib import Path
from typing import Any


class HistoryStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._init_db()
        except (OSError, sqlite3.OperationalError):
            self.db_path = Path(tempfile.gettempdir()) / "veritasguard_history.db"
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._init_db()

    def _connect(self) -> contextlib.closing[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10)
        conn.row_factory = sqlite3.Row
        return contextlib.closing(conn)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS verifications (
                    analysis_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    input_type TEXT NOT NULL,
                    verdict TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    verification_status TEXT NOT NULL,
                    extracted_title TEXT NOT NULL,
                    extracted_text TEXT NOT NULL,
                    report_json TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save_report(self, report_dict: dict[str, Any]) -> None:
        serialized = json.dumps(
            report_dict,
            default=lambda o: o.item() if hasattr(o, "item") else str(o),
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO verifications (
                    analysis_id, created_at, input_type, verdict, confidence,
                    verification_status, extracted_title, extracted_text, report_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report_dict["analysis_id"],
                    report_dict["created_at"],
                    report_dict["input_type"],
                    report_dict["verdict"],
                    float(report_dict["confidence"]),
                    report_dict["verification_status"],
                    report_dict.get("extracted_title", "")[:300],
                    report_dict.get("extracted_text", "")[:1000],
                    serialized,
                ),
            )
            conn.commit()

    def list_recent(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT analysis_id, created_at, input_type, verdict, confidence,
                       verification_status, extracted_title, extracted_text
                FROM verifications
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_report(self, analysis_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT report_json FROM verifications WHERE analysis_id = ?",
                (analysis_id,),
            ).fetchone()
            if not row:
                return None
            return json.loads(row["report_json"])

    def clear_history(self) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM verifications")
            conn.commit()
