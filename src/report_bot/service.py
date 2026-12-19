"""High-level flow shared by the bot command and the scheduled job."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from .config import Settings
from .formatter import format_report
from .report import compute_report
from .sheets import fetch_rows


def target_day(settings: Settings, now: datetime | None = None) -> date:
    now = now or datetime.now(settings.timezone)
    today = now.astimezone(settings.timezone).date()
    return today - timedelta(days=1) if settings.report_day == "yesterday" else today


def build_report_message(settings: Settings) -> str:
    """Read the sheet, compute the report and return the Telegram message."""
    rows = fetch_rows(settings)
    report = compute_report(rows, target_day(settings))
    return format_report(report, settings.currency_symbol)
