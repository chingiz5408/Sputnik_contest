from __future__ import annotations

from aiogram.types import (
    CopyTextButton,
    DisabledButton,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    WebAppInfo,
)


def registration_card_kb(
    full_name: str | None,
    samcoding_account: str | None,
) -> InlineKeyboardMarkup:
    name_btn = (
        InlineKeyboardButton(
            text="✅ Ism va familiya (o'zgartirish)",
            callback_data="reg:field:full_name",
        )
        if full_name
        else InlineKeyboardButton(
            text="👤 Ism va familiya kiritish",
            callback_data="reg:field:full_name",
            style="primary",
        )
    )

    samcoding_btn = (
        InlineKeyboardButton(
            text="✅ SamCoding akkaunt (o'zgartirish)",
            callback_data="reg:field:samcoding",
        )
        if samcoding_account
        else InlineKeyboardButton(
            text="💻 SamCoding akkaunt kiritish",
            callback_data="reg:field:samcoding",
            style="primary",
        )
    )

    if full_name and samcoding_account:
        confirm_btn = InlineKeyboardButton(
            text="🚀 Tasdiqlash va yuborish",
            callback_data="reg:confirm",
            style="success",
        )
    else:
        confirm_btn = InlineKeyboardButton(
            text="🔒 Tasdiqlash (maydonlarni to'ldiring)",
            disabled=DisabledButton(),
        )

    cancel_btn = InlineKeyboardButton(
        text="❌ Bekor qilish",
        callback_data="reg:cancel",
        style="danger",
    )

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [name_btn],
            [samcoding_btn],
            [confirm_btn],
            [cancel_btn],
        ]
    )


def back_to_card_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⬅️ Kartaga qaytish",
                    callback_data="reg:back",
                )
            ]
        ]
    )


def registered_card_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✏️ Ma'lumotlarni tahrirlash",
                    callback_data="reg:edit_saved",
                    style="primary",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🗑 Ro'yxatdan chiqish",
                    callback_data="reg:delete_ask",
                    style="danger",
                )
            ],
        ]
    )


def delete_confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🗑 Ha, o'chirish",
                    callback_data="reg:delete_yes",
                    style="danger",
                ),
                InlineKeyboardButton(
                    text="⬅️ Bekor qilish",
                    callback_data="reg:delete_no",
                ),
            ]
        ]
    )


def start_again_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📝 Qaytadan ro'yxatdan o'tish",
                    callback_data="reg:start_new",
                    style="primary",
                )
            ]
        ]
    )


def widget_fallback_kb(webapp_url: str | None = None) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if webapp_url:
        rows.append(
            [
                InlineKeyboardButton(
                    text="🌐 To'liq Web forma orqali ro'yxatdan o'tish",
                    web_app=WebAppInfo(url=webapp_url),
                    style="primary",
                )
            ]
        )
    rows.append(
        [
            InlineKeyboardButton(
                text="🔄 Oddiy tugmalar orqali to'ldirish",
                callback_data="reg:start_new",
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def webapp_only_kb(webapp_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🌐 Ro'yxatdan o'tish formasini ochish",
                    web_app=WebAppInfo(url=webapp_url),
                    style="primary",
                )
            ]
        ]
    )


def admin_notification_kb(
    samcoding_account: str,
    telegram_id: int,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"📋 Nusxalash: {samcoding_account}",
                    copy_text=CopyTextButton(text=samcoding_account),
                    style="primary",
                )
            ],
            [
                InlineKeyboardButton(
                    text="👤 Telegram profilni ochish",
                    url=f"tg://user?id={telegram_id}",
                )
            ],
        ]
    )
