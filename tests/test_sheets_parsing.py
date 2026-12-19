from datetime import date

import pytest

from report_bot.config import load_settings
from report_bot.exceptions import SheetEmptyError, SheetFormatError
from report_bot.sheets import parse_date, parse_number, parse_rows

HEADER = ["Date", "Product", "Qty", "Unit Price", "Customer"]


@pytest.fixture
def settings(monkeypatch):
    monkeypatch.setattr("report_bot.config.load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    return load_settings(require_google=False)


def test_parses_valid_rows(settings):
    rows = parse_rows([HEADER, ["2026-12-18", "Latte", "2", "4.5", "Jane"]], settings)
    assert len(rows) == 1
    r = rows[0]
    assert (r.day, r.product, r.qty, r.unit_price, r.customer) == (
        date(2026, 12, 18), "Latte", 2, 4.5, "Jane")


def test_skips_bad_rows_but_keeps_good_ones(settings):
    values = [HEADER,
              ["2026-12-18", "Latte", "2", "4.5", "A"],
              ["not-a-date", "Tea", "1", "3", "B"],
              ["2026-12-18", "Tea", "abc", "3", "C"],
              ["2026-12-18", "", "1", "3", "D"],
              ["", "", "", "", ""]]
    rows = parse_rows(values, settings)
    assert [r.customer for r in rows] == ["A"]


def test_empty_sheet(settings):
    with pytest.raises(SheetEmptyError):
        parse_rows([], settings)


def test_header_only(settings):
    with pytest.raises(SheetEmptyError):
        parse_rows([HEADER], settings)


def test_all_rows_malformed(settings):
    with pytest.raises(SheetEmptyError):
        parse_rows([HEADER, ["bad", "Tea", "1", "3", "x"]], settings)


def test_missing_column(settings):
    with pytest.raises(SheetFormatError, match="Unit Price"):
        parse_rows([["Date", "Product", "Qty"], ["2026-12-18", "Tea", "1"]], settings)


def test_custom_column_names(settings, monkeypatch):
    monkeypatch.setenv("COL_QTY", "Quantity")
    s = load_settings(require_google=False)
    header = ["Date", "Product", "Quantity", "Unit Price", "Customer"]
    assert len(parse_rows([header, ["2026-12-18", "Tea", "3", "2", "x"]], s)) == 1


def test_customer_column_optional(settings):
    header = ["Date", "Product", "Qty", "Unit Price"]
    rows = parse_rows([header, ["2026-12-18", "Tea", "3", "2"]], settings)
    assert rows[0].customer == ""


@pytest.mark.parametrize("text,expected", [
    ("12.50", 12.5), ("12,50", 12.5), ("1,234.50", 1234.5),
    ("1.234,50", 1234.5), ("$ 7", 7.0), ("₺3,2", 3.2), ("4", 4.0),
])
def test_parse_number(text, expected):
    assert parse_number(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", ["", "abc", "-"])
def test_parse_number_invalid(text):
    with pytest.raises(ValueError):
        parse_number(text)


@pytest.mark.parametrize("text", ["2026-12-18", "18.12.2026", "18/12/2026"])
def test_parse_date_formats(text):
    assert parse_date(text, "%Y-%m-%d") == date(2026, 12, 18)
