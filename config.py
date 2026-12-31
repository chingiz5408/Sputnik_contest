from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _parse_int_list(raw: str | None) -> tuple[int, ...]:
    if not raw:
        return ()
    result: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if part:
            result.append(int(part))
    return tuple(result)


def _parse_optional_int(raw: str | None) -> int | None:
    if not raw or not raw.strip():
        return None
    return int(raw.strip())


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_ids: tuple[int, ...]
    log_chat_id: int | None
    contest_title: str
    webapp_url: str | None
    db_path: Path


def load_config() -> Config:
    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token or bot_token == "1234567890:YOUR_BOT_TOKEN_HERE":
        raise ValueError(
            "BOT_TOKEN topilmadi! .env faylini yarating va @BotFather tokenini kiriting."
        )

    webapp_url = os.getenv("WEBAPP_URL", "").strip().rstrip("/") or None

    return Config(
        bot_token=bot_token,
        admin_ids=_parse_int_list(os.getenv("ADMIN_IDS")),
        log_chat_id=_parse_optional_int(os.getenv("LOG_CHAT_ID")),
        contest_title=os.getenv("CONTEST_TITLE", "Sputnik Academy Contest").strip()
        or "Sputnik Academy Contest",
        webapp_url=webapp_url,
        db_path=BASE_DIR / "contest.db",
    )
