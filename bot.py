from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

from config import load_config
from database import Database
from handlers import admin_router, registration_router


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    config = load_config()
    db = Database(config.db_path)

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    dp.include_router(admin_router)
    dp.include_router(registration_router)

    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Contestga ro'yxatdan o'tish"),
            BotCommand(command="web", description="Web forma (Mini App) orqali ro'yxatdan o'tish"),
            BotCommand(command="chatid", description="Chat va foydalanuvchi ID sini ko'rish"),
            BotCommand(command="stats", description="(Admin) Ishtirokchilar soni"),
            BotCommand(command="list", description="(Admin) Ishtirokchilar ro'yxati"),
            BotCommand(command="export", description="(Admin) CSV fayl yuklab olish"),
        ]
    )

    logging.info("Bot ishga tushmoqda... (%s)", config.contest_title)
    await dp.start_polling(bot, db=db, config=config)


if __name__ == "__main__":
    asyncio.run(main())
