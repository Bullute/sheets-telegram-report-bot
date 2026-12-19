"""Settings loaded from environment variables / .env."""
import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv

from .exceptions import ConfigError


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    telegram_chat_id: str
    google_credentials_path: Path
    google_sheet_id: str
    worksheet_name: str
    col_date: str
    col_product: str
    col_qty: str
    col_unit_price: str
    col_customer: str
    report_day: str
    timezone: ZoneInfo
    currency_symbol: str
    date_format: str
    log_level: str
    auth_mode: str
    oauth_client_path: Path
    oauth_token_path: Path

    def __repr__(self) -> str:  # never leak the token into logs
        return "Settings(<hidden>)"


def _get(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if value is None or not value.strip():
        if default is None:
            raise ConfigError(f"Missing required setting: {name} (see .env.example)")
        return default
    return value.strip()


def load_settings(env_file: str | Path | None = None, require_telegram: bool = True,
                  require_google: bool = True) -> Settings:
    """Read and validate settings. Raises ConfigError with a clear message."""
    load_dotenv(env_file, override=False)

    token = _get("TELEGRAM_BOT_TOKEN") if require_telegram else os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id = _get("TELEGRAM_CHAT_ID") if require_telegram else os.getenv("TELEGRAM_CHAT_ID", "")
    sheet_id = _get("GOOGLE_SHEET_ID") if require_google else os.getenv("GOOGLE_SHEET_ID", "")

    auth_mode = _get("GOOGLE_AUTH_MODE", "service_account").lower()
    if auth_mode not in {"service_account", "oauth"}:
        raise ConfigError("GOOGLE_AUTH_MODE must be 'service_account' or 'oauth'")

    creds_path = Path(_get("GOOGLE_CREDENTIALS_PATH", "credentials/service_account.json"))
    if require_google and auth_mode == "service_account" and not creds_path.is_file():
        raise ConfigError(f"Google credentials file not found: {creds_path}")

    report_day = _get("REPORT_DAY", "yesterday").lower()
    if report_day not in {"yesterday", "today"}:
        raise ConfigError("REPORT_DAY must be 'yesterday' or 'today'")

    tz_name = _get("TIMEZONE", "Europe/Istanbul")
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise ConfigError(f"Unknown TIMEZONE: {tz_name}") from exc

    return Settings(
        telegram_bot_token=token,
        telegram_chat_id=chat_id,
        google_credentials_path=creds_path,
        google_sheet_id=sheet_id,
        worksheet_name=_get("GOOGLE_WORKSHEET_NAME", "Sales"),
        col_date=_get("COL_DATE", "Date"),
        col_product=_get("COL_PRODUCT", "Product"),
        col_qty=_get("COL_QTY", "Qty"),
        col_unit_price=_get("COL_UNIT_PRICE", "Unit Price"),
        col_customer=_get("COL_CUSTOMER", "Customer"),
        report_day=report_day,
        timezone=tz,
        currency_symbol=_get("CURRENCY_SYMBOL", "$"),
        date_format=_get("DATE_FORMAT", "%Y-%m-%d"),
        log_level=_get("LOG_LEVEL", "INFO").upper(),
        auth_mode=auth_mode,
        oauth_client_path=Path(_get("GOOGLE_OAUTH_CLIENT_PATH", "credentials/oauth_client.json")),
        oauth_token_path=Path(_get("GOOGLE_OAUTH_TOKEN_PATH", "credentials/oauth_token.json")),
    )
