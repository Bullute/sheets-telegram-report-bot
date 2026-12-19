from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from report_bot import bot
from report_bot.config import load_settings
from report_bot.exceptions import ConfigError, SheetEmptyError


@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setattr("report_bot.config.load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    return load_settings(require_google=False)


def make_update_context(settings):
    msg = SimpleNamespace(reply_text=AsyncMock())
    update = SimpleNamespace(effective_message=msg, effective_chat=SimpleNamespace(id=42))
    context = SimpleNamespace(
        bot=SimpleNamespace(send_chat_action=AsyncMock()),
        application=SimpleNamespace(bot_data={"settings": settings}),
    )
    return update, context, msg


async def test_rapor_success(settings, monkeypatch):
    monkeypatch.setattr(bot, "build_report_message", lambda s: "REPORT")
    update, context, msg = make_update_context(settings)
    await bot.rapor(update, context)
    msg.reply_text.assert_awaited_once()
    assert msg.reply_text.await_args.args[0] == "REPORT"


async def test_rapor_known_error_is_reported_to_user(settings, monkeypatch):
    def boom(s):
        raise SheetEmptyError("sheet is empty")
    monkeypatch.setattr(bot, "build_report_message", boom)
    update, context, msg = make_update_context(settings)
    await bot.rapor(update, context)
    sent = msg.reply_text.await_args.args[0]
    assert "Report failed" in sent and "sheet is empty" in sent


async def test_rapor_unexpected_error_hides_details(settings, monkeypatch):
    def boom(s):
        raise RuntimeError("secret internals")
    monkeypatch.setattr(bot, "build_report_message", boom)
    update, context, msg = make_update_context(settings)
    await bot.rapor(update, context)
    sent = msg.reply_text.await_args.args[0]
    assert "secret internals" not in sent
    assert "Unexpected error" in sent


async def test_start_replies_with_help(settings):
    update, context, msg = make_update_context(settings)
    await bot.start(update, context)
    assert "/rapor" in msg.reply_text.await_args.args[0]


async def test_unauthorized_chat_gets_no_reply(settings):
    update, context, msg = make_update_context(settings)
    update.effective_chat = SimpleNamespace(id=999)
    await bot.unauthorized(update, context)
    msg.reply_text.assert_not_awaited()


def test_build_application_registers_handlers(settings):
    app = bot.build_application(settings)
    assert app.bot_data["settings"] is settings
    assert sum(len(h) for h in app.handlers.values()) == 3


def test_non_numeric_chat_id_rejected(settings, monkeypatch):
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "abc")
    with pytest.raises(ConfigError, match="number"):
        bot.build_application(load_settings(require_google=False))
