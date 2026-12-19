"""Send messages to Telegram, with retries and clear errors."""
from __future__ import annotations

import asyncio

from telegram import Bot
from telegram.constants import ParseMode
from telegram.error import (BadRequest, Forbidden, InvalidToken, NetworkError,
                            RetryAfter, TimedOut)

from .exceptions import TelegramSendError
from .logger import get_logger

log = get_logger(__name__)
_ATTEMPTS = 3
_MAX_LEN = 4096  # Telegram's hard limit per message


async def send_message_async(token: str, chat_id: str, text: str) -> None:
    if len(text) > _MAX_LEN:
        text = text[: _MAX_LEN - 1] + "…"
    for attempt in range(1, _ATTEMPTS + 1):
        try:
            async with Bot(token) as bot:
                await bot.send_message(chat_id=chat_id, text=text, parse_mode=ParseMode.HTML)
            log.info("Message sent to chat %s", chat_id)
            return
        except InvalidToken as exc:
            raise TelegramSendError("Invalid bot token. Check TELEGRAM_BOT_TOKEN.") from exc
        except Forbidden as exc:
            raise TelegramSendError(
                "The bot may not message this chat. Open the bot in Telegram and press Start."
            ) from exc
        except BadRequest as exc:
            raise TelegramSendError(
                f"Telegram rejected the message ({exc.message}). Check TELEGRAM_CHAT_ID."
            ) from exc
        except RetryAfter as exc:
            delay = float(exc.retry_after)
            if attempt == _ATTEMPTS:
                raise TelegramSendError("Telegram rate limit hit; try again later.") from exc
            log.warning("Rate limited; waiting %.0fs", delay)
            await asyncio.sleep(delay)
        except (NetworkError, TimedOut) as exc:  # TimedOut is a NetworkError subclass
            if attempt == _ATTEMPTS:
                raise TelegramSendError(f"Could not reach Telegram: {exc}") from exc
            wait = 2 ** attempt
            log.warning("Network error (%s); retry %d/%d in %ds",
                        exc, attempt, _ATTEMPTS - 1, wait)
            await asyncio.sleep(wait)


def send_message(token: str, chat_id: str, text: str) -> None:
    """Synchronous wrapper for scripts."""
    asyncio.run(send_message_async(token, chat_id, text))
