import pytest

from report_bot.config import load_settings
from report_bot.exceptions import ConfigError

KEYS = [
    "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "GOOGLE_SHEET_ID", "GOOGLE_CREDENTIALS_PATH",
    "REPORT_DAY", "TIMEZONE", "COL_DATE", "COL_QTY",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)
    # prevent load_dotenv from reading a real .env during tests
    monkeypatch.setattr("report_bot.config.load_dotenv", lambda *a, **k: None)


def test_missing_token_raises():
    with pytest.raises(ConfigError, match="TELEGRAM_BOT_TOKEN"):
        load_settings(require_google=False)


def test_defaults_and_column_mapping(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    monkeypatch.setenv("COL_QTY", "Quantity")
    s = load_settings(require_google=False)
    assert s.col_date == "Date"
    assert s.col_qty == "Quantity"
    assert s.report_day == "yesterday"


def test_invalid_report_day(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    monkeypatch.setenv("REPORT_DAY", "tomorrow")
    with pytest.raises(ConfigError, match="REPORT_DAY"):
        load_settings(require_google=False)


def test_invalid_timezone(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    monkeypatch.setenv("TIMEZONE", "Mars/Base")
    with pytest.raises(ConfigError, match="TIMEZONE"):
        load_settings(require_google=False)


def test_missing_credentials_file(monkeypatch, tmp_path):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    monkeypatch.setenv("GOOGLE_SHEET_ID", "abc")
    monkeypatch.setenv("GOOGLE_CREDENTIALS_PATH", str(tmp_path / "nope.json"))
    with pytest.raises(ConfigError, match="not found"):
        load_settings()


def test_repr_hides_secrets(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "secret-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    s = load_settings(require_google=False)
    assert "secret-token" not in repr(s)
