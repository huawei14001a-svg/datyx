#!/usr/bin/env python3
"""
💘 Amora — Telegram Dating Bot
Точка входа. Deploy: Railway.app | Обязательная переменная окружения: BOT_TOKEN
"""

import logging

from telegram import BotCommand
from telegram.ext import Application, ContextTypes

import db
from config import BOT_TOKEN
from handlers import register_handlers
from registration import build_registration_conversation

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("amora")


async def on_startup(app: Application) -> None:
    await db.init_db()
    await app.bot.set_my_commands([
        BotCommand("start", "Главное меню / создать анкету"),
        BotCommand("cancel", "Отменить заполнение анкеты"),
    ])
    log.info("Amora запущена, база данных готова.")


def main() -> None:
    if not BOT_TOKEN:
        log.critical("Переменная окружения BOT_TOKEN не задана!")
        raise SystemExit(1)

    app = Application.builder().token(BOT_TOKEN).post_init(on_startup).build()

    # Мастер анкеты — регистрируем первым, чтобы перехватывать шаги диалога
    app.add_handler(build_registration_conversation())
    register_handlers(app)

    log.info("Запуск polling...")
    app.run_polling(
        drop_pending_updates=True,
        allowed_updates=["message", "callback_query"],
    )


if __name__ == "__main__":
    main()
