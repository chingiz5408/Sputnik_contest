from __future__ import annotations

import csv
import html
import io

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, Message

from config import Config
from database import Database

router = Router(name="admin")


def _is_admin(user_id: int | None, config: Config) -> bool:
    return user_id is not None and user_id in config.admin_ids


@router.message(Command("chatid"))
async def cmd_chatid(message: Message) -> None:
    user_id = message.from_user.id if message.from_user else "noma'lum"
    await message.answer(
        f"🆔 <b>Chat ID:</b> <code>{message.chat.id}</code>\n"
        f"👤 <b>Sizning ID:</b> <code>{user_id}</code>"
    )


@router.message(Command("stats"))
async def cmd_stats(message: Message, db: Database, config: Config) -> None:
    if not _is_admin(message.from_user.id if message.from_user else None, config):
        return
    count = db.count_participants()
    await message.answer(
        f"📊 <b>{html.escape(config.contest_title)}</b>\n\n"
        f"Jami ro'yxatdan o'tganlar: <b>{count}</b> nafar"
    )


@router.message(Command("list"))
async def cmd_list(message: Message, db: Database, config: Config) -> None:
    if not _is_admin(message.from_user.id if message.from_user else None, config):
        return

    participants = db.list_participants()
    if not participants:
        await message.answer("📭 Hozircha hech kim ro'yxatdan o'tmagan.")
        return

    lines = [
        f"📋 <b>{html.escape(config.contest_title)}</b> — ishtirokchilar ({len(participants)}):",
        "",
    ]
    for idx, p in enumerate(participants, start=1):
        lines.append(
            f"{idx}. <b>{html.escape(p.full_name)}</b> — <code>{html.escape(p.samcoding_account)}</code>"
        )

    # Telegram xabar uzunligi 4096 belgidan oshmasligi uchun bo'lib yuboramiz
    chunk = ""
    for line in lines:
        if len(chunk) + len(line) + 1 > 3900:
            await message.answer(chunk)
            chunk = line
        else:
            chunk = f"{chunk}\n{line}" if chunk else line
    if chunk:
        await message.answer(chunk)


@router.message(Command("export"))
async def cmd_export(message: Message, db: Database, config: Config) -> None:
    if not _is_admin(message.from_user.id if message.from_user else None, config):
        return

    participants = db.list_participants()
    if not participants:
        await message.answer("📭 Eksport qilish uchun ishtirokchilar yo'q.")
        return

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["#", "Ism va familiya", "SamCoding akkaunt", "Telegram ID", "Telegram username", "Ro'yxatdan o'tgan vaqt"]
    )
    for idx, p in enumerate(participants, start=1):
        writer.writerow(
            [
                idx,
                p.full_name,
                p.samcoding_account,
                p.telegram_id,
                f"@{p.tg_username}" if p.tg_username else "",
                p.created_at,
            ]
        )

    csv_bytes = buffer.getvalue().encode("utf-8-sig")
    doc = BufferedInputFile(csv_bytes, filename="contest_participants.csv")
    await message.answer_document(
        doc,
        caption=f"📥 <b>{html.escape(config.contest_title)}</b> — {len(participants)} nafar ishtirokchi",
    )
