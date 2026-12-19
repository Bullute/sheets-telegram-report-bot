import pytest
from telegram.error import BadRequest, Forbidden, InvalidToken, NetworkError

from report_bot import telegram_client as tc
from report_bot.exceptions import TelegramSendError


class FakeBot:
    behaviour = []  # list of exceptions (or None for success), consumed in order
    sent = []

    def __init__(self, token):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def send_message(self, **kwargs):
        action = FakeBot.behaviour.pop(0)
        if action:
            raise action
        FakeBot.sent.append(kwargs)


@pytest.fixture(autouse=True)
def fake(monkeypatch):
    FakeBot.behaviour, FakeBot.sent = [], []
    monkeypatch.setattr(tc, "Bot", FakeBot)

    async def no_sleep(_):
        pass
    monkeypatch.setattr(tc.asyncio, "sleep", no_sleep)


def test_success():
    FakeBot.behaviour = [None]
    tc.send_message("t", "1", "hello")
    assert FakeBot.sent[0]["text"] == "hello"
    assert FakeBot.sent[0]["parse_mode"] == "HTML"


def test_retries_on_network_error_then_succeeds():
    FakeBot.behaviour = [NetworkError("boom"), None]
    tc.send_message("t", "1", "hi")
    assert len(FakeBot.sent) == 1


def test_gives_up_after_three_network_errors():
    FakeBot.behaviour = [NetworkError("a")] * 3
    with pytest.raises(TelegramSendError, match="Could not reach"):
        tc.send_message("t", "1", "hi")


@pytest.mark.parametrize("exc,match", [
    (InvalidToken("x"), "Invalid bot token"),
    (Forbidden("x"), "press Start"),
    (BadRequest("chat not found"), "TELEGRAM_CHAT_ID"),
])
def test_permanent_errors_do_not_retry(exc, match):
    FakeBot.behaviour = [exc]
    with pytest.raises(TelegramSendError, match=match):
        tc.send_message("t", "1", "hi")
    assert FakeBot.behaviour == []


def test_long_message_truncated():
    FakeBot.behaviour = [None]
    tc.send_message("t", "1", "x" * 5000)
    assert len(FakeBot.sent[0]["text"]) == 4096
