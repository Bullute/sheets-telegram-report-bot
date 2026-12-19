from datetime import date, datetime
from zoneinfo import ZoneInfo

from report_bot.formatter import format_error, format_report
from report_bot.report import SaleRow, compute_report

D = date(2026, 12, 18)
PREV = date(2026, 12, 17)


def rows(prev_qty, qty, product="Latte"):
    return [SaleRow(PREV, "Tea", prev_qty, 10.0), SaleRow(D, product, qty, 10.0)]


def test_decrease_message():
    msg = format_report(compute_report(rows(10, 5), D))
    assert "Daily Sales Report" in msg
    assert "$50.00" in msg
    assert "▼" in msg and "-50.0%" in msg


def test_increase_message():
    msg = format_report(compute_report(rows(5, 10), D))
    assert "▲" in msg and "+100.0%" in msg


def test_no_previous_day_shows_new():
    msg = format_report(compute_report([SaleRow(D, "Tea", 1, 5.0)], D))
    assert "(new)" in msg


def test_no_sales_day():
    msg = format_report(compute_report([SaleRow(PREV, "Tea", 1, 5.0)], D))
    assert "No sales recorded" in msg
    assert "$5.00" in msg  # previous day's revenue mentioned


def test_html_in_product_name_is_escaped():
    msg = format_report(compute_report(rows(1, 1, product="<b>Evil & Co</b>"), D))
    assert "&lt;b&gt;Evil &amp; Co&lt;/b&gt;" in msg


def test_thousands_separator_and_currency():
    msg = format_report(compute_report([SaleRow(D, "TV", 3, 1500.0)], D), currency="€")
    assert "€4,500.00" in msg


def test_error_message_escaped():
    assert "&lt;x&gt;" in format_error("<x>")


def test_target_day_yesterday_and_today(monkeypatch):
    from report_bot.config import load_settings
    from report_bot.service import target_day
    monkeypatch.setattr("report_bot.config.load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    now = datetime(2026, 12, 19, 9, 0, tzinfo=ZoneInfo("Europe/Istanbul"))
    assert target_day(load_settings(require_google=False), now) == date(2026, 12, 18)
    monkeypatch.setenv("REPORT_DAY", "today")
    assert target_day(load_settings(require_google=False), now) == date(2026, 12, 19)
