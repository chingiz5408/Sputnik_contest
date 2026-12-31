from __future__ import annotations

import html
import json
import logging
import re
from urllib.parse import urlparse

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, WidgetQuery

from config import Config
from database import Database, Participant
from keyboards import (
    admin_notification_kb,
    back_to_card_kb,
    delete_confirm_kb,
    registered_card_kb,
    registration_card_kb,
    start_again_kb,
    webapp_only_kb,
    widget_fallback_kb,
)
from widget import WIDGET_HTML, build_widget_chat_data

logger = logging.getLogger(__name__)
router = Router(name="registration")

# 64 baytdan uzun ma'lumotlarni qismlarga bo'lib yig'ish uchun bufer
_widget_buffers: dict[tuple[int, int | None], dict[int, str]] = {}
_CHUNK_RE = re.compile(r"^d(\d+)/(\d+):(.*)$", re.DOTALL)


class RegistrationStates(StatesGroup):
    filling = State()
    waiting_full_name = State()
    waiting_samcoding = State()


def _format_card_text(
    contest_title: str,
    full_name: str | None,
    samcoding_account: str | None,
    *,
    prompt: str | None = None,
    error: str | None = None,
) -> str:
    name_val = (
        f"<b>{html.escape(full_name)}</b>"
        if full_name
        else "<i>(kiritilmagan)</i>"
    )
    sam_val = (
        f"<code>{html.escape(samcoding_account)}</code>"
        if samcoding_account
        else "<i>(kiritilmagan)</i>"
    )

    lines = [
        f"🏆 <b>{html.escape(contest_title)}</b> — ro'yxatdan o'tish",
        "",
        f"👤 <b>Ism va familiya:</b> {name_val}",
        f"💻 <b>SamCoding akkaunt:</b> {sam_val}",
    ]

    if error:
        lines.extend(["", f"⚠️ <i>{html.escape(error)}</i>"])

    if prompt:
        lines.extend(["", f"👇 {prompt}"])
    elif full_name and samcoding_account:
        lines.extend(
            [
                "",
                "✅ Barcha maydonlar to'ldirildi. Tekshirib, <b>Tasdiqlash</b> tugmasini bosing.",
            ]
        )
    else:
        lines.extend(
            [
                "",
                "Quyidagi tugmalardan birini bosib ma'lumotlaringizni kiriting:",
            ]
        )

    return "\n".join(lines)


def _format_registered_text(contest_title: str, participant: Participant) -> str:
    return "\n".join(
        [
            f"🏆 <b>{html.escape(contest_title)}</b>",
            "",
            "✅ <b>Siz muvaffaqiyatli ro'yxatdan o'tgansiz!</b>",
            "",
            f"👤 <b>Ism va familiya:</b> {html.escape(participant.full_name)}",
            f"💻 <b>SamCoding akkaunt:</b> <code>{html.escape(participant.samcoding_account)}</code>",
            "",
            "Ma'lumotlarda xatolik bo'lsa, quyidagi tugma orqali tahrirlashingiz mumkin.",
        ]
    )


def _normalize_samcoding(raw: str) -> str:
    value = raw.strip()
    if value.startswith(("http://", "https://")):
        parsed = urlparse(value)
        parts = [p for p in parsed.path.split("/") if p]
        if parts:
            value = parts[-1]
    value = value.lstrip("@").strip()
    return value


async def _update_card_message(
    bot: Bot,
    chat_id: int,
    state: FSMContext,
    text: str,
    reply_markup,
) -> None:
    data = await state.get_data()
    card_message_id = data.get("card_message_id")
    if card_message_id:
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=card_message_id,
                text=text,
                reply_markup=reply_markup,
            )
            return
        except TelegramBadRequest as exc:
            if "message is not modified" in str(exc).lower():
                return

    sent = await bot.send_message(
        chat_id=chat_id,
        text=text,
        reply_markup=reply_markup,
    )
    await state.update_data(card_message_id=sent.message_id)


async def _notify_admins(
    bot: Bot,
    config: Config,
    participant: Participant,
    *,
    is_new: bool,
    total_count: int,
) -> None:
    targets: list[int] = []
    if config.log_chat_id is not None:
        targets.append(config.log_chat_id)
    else:
        targets.extend(config.admin_ids)

    if not targets:
        return

    badge = "🆕 Yangi ishtirokchi" if is_new else "✏️ Ma'lumot yangilandi"
    tg_username = f"@{participant.tg_username}" if participant.tg_username else "yo'q"
    text = "\n".join(
        [
            f"{badge} — <b>{html.escape(config.contest_title)}</b>",
            "",
            f"👤 <b>Ism va familiya:</b> {html.escape(participant.full_name)}",
            f"💻 <b>SamCoding akkaunt:</b> <code>{html.escape(participant.samcoding_account)}</code>",
            f"📱 <b>Telegram:</b> <a href=\"tg://user?id={participant.telegram_id}\">{participant.telegram_id}</a> ({html.escape(tg_username)})",
            f"📊 <b>Jami ishtirokchilar:</b> {total_count}",
        ]
    )
    kb = admin_notification_kb(participant.samcoding_account, participant.telegram_id)

    for chat_id in targets:
        try:
            await bot.send_message(chat_id=chat_id, text=text, reply_markup=kb)
        except Exception as exc:
            logger.warning("Admin/guruhga (%s) xabar yuborilmadi: %s", chat_id, exc)


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    state: FSMContext,
    bot: Bot,
    db: Database,
    config: Config,
) -> None:
    await state.clear()
    user = message.from_user
    if user is None:
        return

    existing = db.get_participant(user.id)

    # Shaxsiy chatda Telegram Bot API 10.4+ HTML Widget (xabar ichidagi UI forma) yuboramiz
    if message.chat.type == "private":
        chat_data = build_widget_chat_data(
            contest_title=config.contest_title,
            full_name=existing.full_name if existing else "",
            samcoding_account=existing.samcoding_account if existing else "",
            registered=existing is not None,
        )
        try:
            await bot.send_widget(
                chat_id=message.chat.id,
                html=WIDGET_HTML,
                height=320,
                chat_data=chat_data,
                allow_queries=True,
                caption=f"🏆 <b>{html.escape(config.contest_title)}</b> — quyidagi formani to'ldiring",
                show_caption_above_media=True,
                reply_markup=widget_fallback_kb(config.webapp_url),
            )
            return
        except TelegramBadRequest as exc:
            logger.warning("sendWidget ishlamadi, oddiy kartaga o'tilmoqda: %s", exc)

    # Zaxira (fallback) rejim: oddiy inline tugmali interaktiv karta
    if existing:
        await message.answer(
            _format_registered_text(config.contest_title, existing),
            reply_markup=registered_card_kb(),
        )
        return

    sent = await message.answer(
        _format_card_text(config.contest_title, None, None),
        reply_markup=registration_card_kb(None, None),
    )
    await state.set_state(RegistrationStates.filling)
    await state.update_data(
        card_message_id=sent.message_id,
        full_name=None,
        samcoding_account=None,
    )


@router.message(Command("web"))
async def cmd_web(message: Message, config: Config) -> None:
    if not config.webapp_url:
        await message.answer(
            "⚠️ Web forma hali ulanmagan.\n"
            "<code>.env</code> faylidagi <code>WEBAPP_URL</code> ga Django sahifasining HTTPS manzilini kiriting."
        )
        return
    await message.answer(
        f"🌐 <b>{html.escape(config.contest_title)}</b>\n\n"
        "Quyidagi tugmani bosib Telegram ichidagi to‘liq ro‘yxatdan o‘tish formasini oching:",
        reply_markup=webapp_only_kb(config.webapp_url),
    )


@router.widget_query()
async def handle_widget_query(
    query: WidgetQuery,
    bot: Bot,
    db: Database,
    config: Config,
) -> None:
    user = query.from_user
    data = query.data or ""
    buf_key = (user.id, query.message_id)

    async def _sync_widget_data(
        full_name: str = "",
        samcoding: str = "",
        registered: bool = False,
    ) -> None:
        if query.chat and query.message_id:
            try:
                await bot.edit_message_widget_data(
                    chat_id=query.chat.id,
                    message_id=query.message_id,
                    chat_data=build_widget_chat_data(
                        contest_title=config.contest_title,
                        full_name=full_name,
                        samcoding_account=samcoding,
                        registered=registered,
                    ),
                )
            except TelegramBadRequest as exc:
                logger.warning("editMessageWidgetData xatosi: %s", exc)

    if data == "del":
        _widget_buffers.pop(buf_key, None)
        db.delete_participant(user.id)
        await _sync_widget_data("", "", False)
        await query.answer(data=json.dumps({"ok": True}))
        return

    match = _CHUNK_RE.match(data)
    if not match:
        await query.answer(
            data=json.dumps({"ok": False, "error": "Noma'lum so'rov formati."})
        )
        return

    idx = int(match.group(1))
    total = int(match.group(2))
    chunk = match.group(3)

    if total < 1 or total > 5 or idx < 1 or idx > total:
        _widget_buffers.pop(buf_key, None)
        await query.answer(
            data=json.dumps({"ok": False, "error": "Ma'lumot hajmi chegaradan oshdi."})
        )
        return

    if idx == 1:
        _widget_buffers[buf_key] = {}

    parts_map = _widget_buffers.setdefault(buf_key, {})
    parts_map[idx] = chunk

    if len(parts_map) < total:
        await query.answer(data=json.dumps({"ok": True, "part": idx}))
        return

    full_payload = "".join(parts_map.get(i, "") for i in range(1, total + 1))
    _widget_buffers.pop(buf_key, None)

    if "\n" not in full_payload:
        await query.answer(
            data=json.dumps({"ok": False, "error": "Maydonlar noto'g'ri yuborildi."})
        )
        return

    raw_name, raw_samcoding = full_payload.split("\n", 1)
    full_name = re.sub(r"\s+", " ", raw_name.strip())
    samcoding = _normalize_samcoding(raw_samcoding)

    if len(full_name) < 3 or len(full_name) > 100 or len(full_name.split(" ")) < 2:
        await query.answer(
            data=json.dumps(
                {
                    "ok": False,
                    "error": "Ism va familiyangizni to'liq kiriting (kamida 2 so'z).",
                },
                ensure_ascii=False,
            )
        )
        return

    if len(samcoding) < 2 or len(samcoding) > 64 or " " in samcoding:
        await query.answer(
            data=json.dumps(
                {
                    "ok": False,
                    "error": "SamCoding username noto'g'ri (bo'sh joysiz, 2-64 belgi).",
                },
                ensure_ascii=False,
            )
        )
        return

    participant, is_new = db.upsert_participant(
        telegram_id=user.id,
        tg_username=user.username,
        full_name=full_name,
        samcoding_account=samcoding,
    )
    total_count = db.count_participants()

    await _sync_widget_data(
        participant.full_name,
        participant.samcoding_account,
        True,
    )
    await query.answer(
        data=json.dumps(
            {
                "ok": True,
                "full_name": participant.full_name,
                "samcoding": participant.samcoding_account,
            },
            ensure_ascii=False,
        )
    )
    await _notify_admins(
        bot,
        config,
        participant,
        is_new=is_new,
        total_count=total_count,
    )


@router.callback_query(F.data == "reg:start_new")
async def cb_start_new(
    callback: CallbackQuery,
    state: FSMContext,
    config: Config,
) -> None:
    await state.clear()
    await state.set_state(RegistrationStates.filling)
    text = _format_card_text(config.contest_title, None, None)
    kb = registration_card_kb(None, None)
    if callback.message:
        try:
            await callback.message.edit_text(text, reply_markup=kb)
            card_id = callback.message.message_id
        except TelegramBadRequest:
            sent = await callback.message.answer(text, reply_markup=kb)
            card_id = sent.message_id
        await state.update_data(
            card_message_id=card_id,
            full_name=None,
            samcoding_account=None,
        )
    await callback.answer()


@router.callback_query(F.data == "reg:edit_saved")
async def cb_edit_saved(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    config: Config,
) -> None:
    user = callback.from_user
    existing = db.get_participant(user.id)
    full_name = existing.full_name if existing else None
    samcoding = existing.samcoding_account if existing else None

    await state.set_state(RegistrationStates.filling)
    if callback.message:
        await state.update_data(
            card_message_id=callback.message.message_id,
            full_name=full_name,
            samcoding_account=samcoding,
        )
        await callback.message.edit_text(
            _format_card_text(config.contest_title, full_name, samcoding),
            reply_markup=registration_card_kb(full_name, samcoding),
        )
    await callback.answer()


@router.callback_query(F.data == "reg:field:full_name")
async def cb_ask_full_name(
    callback: CallbackQuery,
    state: FSMContext,
    config: Config,
) -> None:
    data = await state.get_data()
    full_name = data.get("full_name")
    samcoding = data.get("samcoding_account")
    if callback.message:
        await state.update_data(card_message_id=callback.message.message_id)
        await callback.message.edit_text(
            _format_card_text(
                config.contest_title,
                full_name,
                samcoding,
                prompt="<b>Ism va familiyangizni</b> yozib yuboring (masalan: <i>Ali Valiyev</i>):",
            ),
            reply_markup=back_to_card_kb(),
        )
    await state.set_state(RegistrationStates.waiting_full_name)
    await callback.answer()


@router.callback_query(F.data == "reg:field:samcoding")
async def cb_ask_samcoding(
    callback: CallbackQuery,
    state: FSMContext,
    config: Config,
) -> None:
    data = await state.get_data()
    full_name = data.get("full_name")
    samcoding = data.get("samcoding_account")
    if callback.message:
        await state.update_data(card_message_id=callback.message.message_id)
        await callback.message.edit_text(
            _format_card_text(
                config.contest_title,
                full_name,
                samcoding,
                prompt="<b>SamCoding</b> platformasidagi username (login) yoki profil havolasini yuboring:",
            ),
            reply_markup=back_to_card_kb(),
        )
    await state.set_state(RegistrationStates.waiting_samcoding)
    await callback.answer()


@router.callback_query(F.data == "reg:back")
async def cb_back_to_card(
    callback: CallbackQuery,
    state: FSMContext,
    config: Config,
) -> None:
    data = await state.get_data()
    full_name = data.get("full_name")
    samcoding = data.get("samcoding_account")
    await state.set_state(RegistrationStates.filling)
    if callback.message:
        await callback.message.edit_text(
            _format_card_text(config.contest_title, full_name, samcoding),
            reply_markup=registration_card_kb(full_name, samcoding),
        )
    await callback.answer()


@router.message(RegistrationStates.waiting_full_name, F.text)
async def handle_full_name_input(
    message: Message,
    state: FSMContext,
    bot: Bot,
    config: Config,
) -> None:
    raw = (message.text or "").strip()
    cleaned = re.sub(r"\s+", " ", raw)

    # Chat toza turishi uchun foydalanuvchi yuborgan matnni o'chirishga urinamiz
    try:
        await message.delete()
    except TelegramBadRequest:
        pass

    data = await state.get_data()
    samcoding = data.get("samcoding_account")

    if len(cleaned) < 3 or len(cleaned) > 100 or len(cleaned.split(" ")) < 2:
        await _update_card_message(
            bot,
            message.chat.id,
            state,
            _format_card_text(
                config.contest_title,
                data.get("full_name"),
                samcoding,
                error="Iltimos, ism va familiyangizni to'liq kiriting (kamida 2 ta so'z, masalan: Ali Valiyev).",
                prompt="<b>Ism va familiyangizni</b> qaytadan yuboring:",
            ),
            back_to_card_kb(),
        )
        return

    await state.update_data(full_name=cleaned)
    await state.set_state(RegistrationStates.filling)
    await _update_card_message(
        bot,
        message.chat.id,
        state,
        _format_card_text(config.contest_title, cleaned, samcoding),
        registration_card_kb(cleaned, samcoding),
    )


@router.message(RegistrationStates.waiting_samcoding, F.text)
async def handle_samcoding_input(
    message: Message,
    state: FSMContext,
    bot: Bot,
    config: Config,
) -> None:
    cleaned = _normalize_samcoding(message.text or "")

    try:
        await message.delete()
    except TelegramBadRequest:
        pass

    data = await state.get_data()
    full_name = data.get("full_name")

    if len(cleaned) < 2 or len(cleaned) > 64 or " " in cleaned:
        await _update_card_message(
            bot,
            message.chat.id,
            state,
            _format_card_text(
                config.contest_title,
                full_name,
                data.get("samcoding_account"),
                error="SamCoding username noto'g'ri ko'rinishda (bo'sh joy bo'lmasligi, 2-64 belgi bo'lishi kerak).",
                prompt="<b>SamCoding</b> username'ingizni qaytadan yuboring:",
            ),
            back_to_card_kb(),
        )
        return

    await state.update_data(samcoding_account=cleaned)
    await state.set_state(RegistrationStates.filling)
    await _update_card_message(
        bot,
        message.chat.id,
        state,
        _format_card_text(config.contest_title, full_name, cleaned),
        registration_card_kb(full_name, cleaned),
    )


@router.callback_query(F.data == "reg:confirm")
async def cb_confirm(
    callback: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    db: Database,
    config: Config,
) -> None:
    data = await state.get_data()
    full_name = data.get("full_name")
    samcoding = data.get("samcoding_account")

    if not full_name or not samcoding:
        await callback.answer("Avval barcha maydonlarni to'ldiring!", show_alert=True)
        return

    user = callback.from_user
    participant, is_new = db.upsert_participant(
        telegram_id=user.id,
        tg_username=user.username,
        full_name=full_name,
        samcoding_account=samcoding,
    )
    total_count = db.count_participants()

    await state.clear()
    if callback.message:
        await callback.message.edit_text(
            _format_registered_text(config.contest_title, participant),
            reply_markup=registered_card_kb(),
        )

    await callback.answer("Ro'yxatdan o'tish tasdiqlandi! ✅")
    await _notify_admins(
        bot,
        config,
        participant,
        is_new=is_new,
        total_count=total_count,
    )


@router.callback_query(F.data == "reg:cancel")
async def cb_cancel(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    config: Config,
) -> None:
    await state.clear()
    existing = db.get_participant(callback.from_user.id)
    if callback.message:
        if existing:
            await callback.message.edit_text(
                _format_registered_text(config.contest_title, existing),
                reply_markup=registered_card_kb(),
            )
        else:
            await callback.message.edit_text(
                "❌ Ro'yxatdan o'tish bekor qilindi.",
                reply_markup=start_again_kb(),
            )
    await callback.answer("Bekor qilindi")


@router.callback_query(F.data == "reg:delete_ask")
async def cb_delete_ask(callback: CallbackQuery) -> None:
    if callback.message:
        await callback.message.edit_text(
            "⚠️ Rostdan ham contest ro'yxatidan chiqmoqchimisiz?",
            reply_markup=delete_confirm_kb(),
        )
    await callback.answer()


@router.callback_query(F.data == "reg:delete_no")
async def cb_delete_no(
    callback: CallbackQuery,
    db: Database,
    config: Config,
) -> None:
    existing = db.get_participant(callback.from_user.id)
    if callback.message and existing:
        await callback.message.edit_text(
            _format_registered_text(config.contest_title, existing),
            reply_markup=registered_card_kb(),
        )
    await callback.answer()


@router.callback_query(F.data == "reg:delete_yes")
async def cb_delete_yes(
    callback: CallbackQuery,
    db: Database,
) -> None:
    db.delete_participant(callback.from_user.id)
    if callback.message:
        await callback.message.edit_text(
            "🗑 Siz ro'yxatdan o'chirildingiz.",
            reply_markup=start_again_kb(),
        )
    await callback.answer("O'chirildi")
