from __future__ import annotations

import hashlib
import hmac
import html
import json
import logging
import sqlite3
import urllib.request
from datetime import datetime, timezone
from urllib.parse import parse_qsl

from django.conf import settings

logger = logging.getLogger(__name__)


def verify_telegram_init_data(init_data: str) -> dict | None:
    """Verify Telegram WebApp initData HMAC-SHA256 signature and return user dict."""
    if not init_data or not settings.BOT_TOKEN:
        return None

    parsed = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = parsed.pop("hash", None)
    if not received_hash:
        return None

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
    secret_key = hmac.new(
        b"WebAppData",
        settings.BOT_TOKEN.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    computed_hash = hmac.new(
        secret_key,
        data_check_string.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(computed_hash, received_hash):
        return None

    raw_user = parsed.get("user")
    if not raw_user:
        return None
    try:
        return json.loads(raw_user)
    except json.JSONDecodeError:
        return None


def sync_to_bot_database(
    telegram_id: int | None,
    tg_username: str,
    full_name: str,
    samcoding_account: str,
) -> None:
    """Keep the bot's contest.db in sync so /stats, /list, /export stay up to date."""
    if not telegram_id:
        return
    try:
        now = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
        with sqlite3.connect(settings.BOT_DB_PATH) as conn:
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
            cur = conn.execute(
                "SELECT 1 FROM participants WHERE telegram_id = ?",
                (telegram_id,),
            ).fetchone()
            if cur is None:
                conn.execute(
                    """
                    INSERT INTO participants (
                        telegram_id, tg_username, full_name, samcoding_account, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (telegram_id, tg_username or None, full_name, samcoding_account, now, now),
                )
            else:
                conn.execute(
                    """
                    UPDATE participants
                    SET tg_username = ?, full_name = ?, samcoding_account = ?, updated_at = ?
                    WHERE telegram_id = ?
                    """,
                    (tg_username or None, full_name, samcoding_account, now, telegram_id),
                )
            conn.commit()
    except Exception as exc:
        logger.warning("contest.db bilan sinxronlashda xatolik: %s", exc)


def notify_telegram_admins(
    student,
    *,
    is_new: bool,
    total_count: int,
) -> None:
    """Send registration notification to LOG_CHAT_ID or ADMIN_IDS via Bot API."""
    if not settings.BOT_TOKEN:
        return

    targets: list[int] = []
    if settings.LOG_CHAT_ID and settings.LOG_CHAT_ID.lstrip("-").isdigit():
        targets.append(int(settings.LOG_CHAT_ID))
    else:
        targets.extend(settings.ADMIN_IDS)

    if not targets:
        return

    badge = "🌐 Yangi ishtirokchi (WebApp)" if is_new else "✏️ Ma'lumot yangilandi (WebApp)"
    tg_line = (
        f'<a href="tg://user?id={student.telegram_id}">{student.telegram_id}</a>'
        f' ({html.escape("@" + student.tg_username) if student.tg_username else "username yo‘q"})'
        if student.telegram_id
        else "Brauzer orqali"
    )
    lines = [
        f"{badge} — <b>{html.escape(settings.CONTEST_TITLE)}</b>",
        "",
        f"🎫 <b>Chipta kodi:</b> <code>{html.escape(student.ticket_code)}</code>",
        f"👤 <b>Ism va familiya:</b> {html.escape(student.full_name)}",
        f"💻 <b>SamCoding akkaunt:</b> <code>{html.escape(student.samcoding_account)}</code>",
        f"🎂 <b>Yosh:</b> {student.age}",
    ]
    if student.phone:
        lines.append(f"📞 <b>Telefon:</b> <code>{html.escape(student.phone)}</code>")
    if student.school:
        lines.append(f"🏫 <b>Maktab / O‘quv joyi:</b> {html.escape(student.school)}")
    lines.extend(
        [
            f"📱 <b>Telegram:</b> {tg_line}",
            f"📊 <b>Jami (Web baza):</b> {total_count}",
        ]
    )
    text = "\n".join(lines)

    api_url = f"https://api.telegram.org/bot{settings.BOT_TOKEN}/sendMessage"
    for chat_id in targets:
        payload = json.dumps(
            {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            api_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5):
                pass
        except Exception as exc:
            logger.warning("Telegram admin xabari yuborilmadi (%s): %s", chat_id, exc)


def notify_student_ticket(student, *, is_new: bool) -> None:
    """Send the participant's contest ticket code directly to their Telegram chat."""
    if not settings.BOT_TOKEN or not student.telegram_id:
        return

    league = "O‘smirlar ligasi" if student.age <= 16 else "Katta yosh"
    header = (
        "🎉 <b>Tabriklaymiz! Siz muvaffaqiyatli ro‘yxatdan o‘tdingiz!</b>"
        if is_new
        else "✏️ <b>Ro‘yxatdan o‘tish ma’lumotlaringiz yangilandi!</b>"
    )

    text = "\n".join(
        [
            header,
            "",
            f"🏆 <b>{html.escape(settings.CONTEST_TITLE)}</b>",
            f"🎫 <b>Ishtirokchi chipta kodi:</b> <code>{html.escape(student.ticket_code)}</code>",
            f"👤 <b>Ism va familiya:</b> {html.escape(student.full_name)}",
            f"💻 <b>SamCoding akkaunt:</b> <code>{html.escape(student.samcoding_account)}</code>",
            f"🎂 <b>Yosh:</b> {student.age} yosh ({league})",
            "",
            "📌 Ushbu chipta kodini saqlab qo‘ying. Barcha ishtirokchilarga omad tilaymiz!",
        ]
    )

    payload = json.dumps(
        {
            "chat_id": student.telegram_id,
            "text": text,
            "parse_mode": "HTML",
            "reply_markup": {
                "inline_keyboard": [
                    [
                        {
                            "text": f"📋 Chipta kodini nusxalash: {student.ticket_code}",
                            "copy_text": {"text": student.ticket_code},
                            "style": "primary",
                        }
                    ]
                ]
            },
        }
    ).encode("utf-8")

    api_url = f"https://api.telegram.org/bot{settings.BOT_TOKEN}/sendMessage"
    req = urllib.request.Request(
        api_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5):
            pass
    except Exception as exc:
        logger.warning(
            "Ishtirokchiga (%s) chipta kodi yuborilmadi: %s",
            student.telegram_id,
            exc,
        )
