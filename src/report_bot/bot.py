"""Interactive Telegram bot: /rapor (or /report) returns the report on demand."""
from __future__ import annotations

import asyncio

from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import (Application, ApplicationBuilder, CommandHandler,
                          ContextTypes, MessageHandler, filters)

from .config import Settings
from .exceptions import ConfigError, ReportBotError
from .formatter import format_error
from .logger import get_logger
from .service import build_report_message

log = get_logger(__name__)

HELP_TEXT = (
    "👋 <b>Sales Report Bot</b>\n\n"
    "/rapor or /report - get the sales report now\n"
    "/help - show this message\n\n"
    "A report is also sent automatically every day."
)


def _settings(context: ContextTypes.DEFAULT_TYPE) -> Settings:
    return context.application.bot_data["settings"]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(HELP_TEXT, parse_mode=ParseMode.HTML)


async def rapor(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    log.info("/rapor requested from chat %s", update.effective_chat.id)
    await context.bot.send_chat_action(update.effective_chat.id, ChatAction.TYPING)
    try:
        # gspread is blocking; keep the event loop responsive
        text = await asyncio.to_thread(build_report_message, _settings(context))
    except ReportBotError as exc:
        log.error("Report failed: %s", exc)
        text = format_error(str(exc))
    except Exception:  # noqa: BLE001 - never leave the user without an answer
        log.exception("Unexpected error while building the report")
        text = format_error("Unexpected error. Check logs/bot.log for details.")
    await message.reply_text(text, parse_mode=ParseMode.HTML)


async def unauthorized(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Messages from any other chat are logged and ignored (no reply)."""
    chat = update.effective_chat
    log.warning("Ignored message from unauthorized chat %s", chat.id if chat else "?")


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("Unhandled bot error: %s", context.error, exc_info=context.error)


def parse_chat_id(settings: Settings) -> int:
    try:
        return int(settings.telegram_chat_id)
    except ValueError as exc:
        raise ConfigError("TELEGRAM_CHAT_ID must be a number (e.g. 123456789).") from exc


def build_application(settings: Settings) -> Application:
    chat_id = parse_chat_id(settings)
    allowed = filters.Chat(chat_id=chat_id)

    app = ApplicationBuilder().token(settings.telegram_bot_token).build()
    app.bot_data["settings"] = settings

    app.add_handler(CommandHandler(["start", "help"], start, filters=allowed))
    app.add_handler(CommandHandler(["rapor", "report"], rapor, filters=allowed))
    app.add_handler(MessageHandler(~allowed, unauthorized))
    app.add_error_handler(on_error)
    return app
