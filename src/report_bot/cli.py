"""Command-line entry points: bot | send | preview | auth."""
from __future__ import annotations

import argparse
import sys

from telegram import Update

from .config import Settings, load_settings
from .exceptions import ReportBotError
from .formatter import format_error
from .logger import get_logger, setup_logging
from .service import build_report_message
from .telegram_client import send_message

log = get_logger(__name__)


def cmd_send(settings: Settings) -> int:
    """One-shot: build the report and push it to Telegram (for the scheduler)."""
    try:
        text = build_report_message(settings)
    except ReportBotError as exc:
        log.error("Daily report failed: %s", exc)
        text = format_error(str(exc))
        try:  # best effort: tell the owner something went wrong
            send_message(settings.telegram_bot_token, settings.telegram_chat_id, text)
        except ReportBotError as notify_exc:
            log.error("Could not deliver the error notice either: %s", notify_exc)
        return 1
    except Exception:  # noqa: BLE001
        log.exception("Unexpected error while building the daily report")
        return 1
    try:
        send_message(settings.telegram_bot_token, settings.telegram_chat_id, text)
    except ReportBotError as exc:
        log.error("Daily report could not be delivered: %s", exc)
        return 1
    return 0


def cmd_bot(settings: Settings) -> int:
    from .bot import build_application

    app = build_application(settings)
    log.info("Bot started. Waiting for commands (Ctrl+C to stop).")
    app.run_polling(allowed_updates=Update.ALL_TYPES)
    return 0


def cmd_auth(settings: Settings) -> int:
    """One-time Google sign-in for GOOGLE_AUTH_MODE=oauth."""
    from .auth import run_oauth_flow

    if settings.auth_mode != "oauth":
        log.error("GOOGLE_AUTH_MODE is 'service_account'; nothing to sign in to. "
                  "Set GOOGLE_AUTH_MODE=oauth in .env to use this command.")
        return 1
    path = run_oauth_flow(settings)
    log.info("Signed in. Token stored at %s", path)
    return 0


def cmd_preview(settings: Settings) -> int:
    """Print the report to the console without sending anything."""
    try:
        print(build_report_message(settings))
    except ReportBotError as exc:
        log.error("Preview failed: %s", exc)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="report-bot", description=__doc__)
    parser.add_argument("command", choices=["bot", "send", "preview", "auth"],
                        help="bot: listen for /rapor | send: send today's report once "
                             "| preview: print the report locally "
                             "| auth: one-time Google sign-in (oauth mode)")
    args = parser.parse_args(argv)

    try:
        settings = load_settings(
            require_telegram=args.command not in {"preview", "auth"},
            require_google=args.command != "auth",
        )
    except ReportBotError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    setup_logging(settings.log_level)

    handler = {"bot": cmd_bot, "send": cmd_send, "preview": cmd_preview,
               "auth": cmd_auth}[args.command]
    try:
        return handler(settings)
    except ReportBotError as exc:
        log.error("%s", exc)
        return 1
    except KeyboardInterrupt:
        log.info("Stopped by user.")
        return 0
