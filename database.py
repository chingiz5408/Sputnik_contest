from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class Participant:
    telegram_id: int
    tg_username: str | None
    full_name: str
    samcoding_account: str
    created_at: str
    updated_at: str


class Database:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS participants (
                    telegram_id INTEGER PRIMARY KEY,
                    tg_username TEXT,
                    full_name TEXT NOT NULL,
                    samcoding_account TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def get_participant(self, telegram_id: int) -> Participant | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM participants WHERE telegram_id = ?",
                (telegram_id,),
            ).fetchone()
        if row is None:
            return None
        return Participant(**dict(row))

    def upsert_participant(
        self,
        telegram_id: int,
        tg_username: str | None,
        full_name: str,
        samcoding_account: str,
    ) -> tuple[Participant, bool]:
        """Insert or update a participant. Returns (participant, is_new)."""
        now = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
        existing = self.get_participant(telegram_id)
        is_new = existing is None

        with self._connect() as conn:
            if is_new:
                conn.execute(
                    """
                    INSERT INTO participants (
                        telegram_id, tg_username, full_name, samcoding_account, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (telegram_id, tg_username, full_name, samcoding_account, now, now),
                )
            else:
                conn.execute(
                    """
                    UPDATE participants
                    SET tg_username = ?, full_name = ?, samcoding_account = ?, updated_at = ?
                    WHERE telegram_id = ?
                    """,
                    (tg_username, full_name, samcoding_account, now, telegram_id),
                )
            conn.commit()

        participant = self.get_participant(telegram_id)
        assert participant is not None
        return participant, is_new

    def delete_participant(self, telegram_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM participants WHERE telegram_id = ?",
                (telegram_id,),
            )
            conn.commit()
            return cur.rowcount > 0

    def list_participants(self) -> list[Participant]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM participants ORDER BY created_at ASC"
            ).fetchall()
        return [Participant(**dict(row)) for row in rows]

    def count_participants(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM participants").fetchone()
        return int(row["cnt"]) if row else 0
