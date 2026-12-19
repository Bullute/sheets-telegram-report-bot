from datetime import date

import pytest

from report_bot.report import SaleRow, compute_report

D = date(2026, 12, 18)
PREV = date(2026, 12, 17)


def row(day, product, qty, price, customer="Acme"):
    return SaleRow(day, product, qty, price, customer)


def test_totals_and_top_product():
    rows = [
        row(D, "Coffee", 3, 4.0),
        row(D, "Tea", 1, 3.0),
        row(D, "Coffee", 2, 4.0),
    ]
    r = compute_report(rows, D)
    assert r.total_units == 6
    assert r.total_revenue == pytest.approx(23.0)
    assert r.order_count == 3
    assert r.top_product == "Coffee"
    assert r.top_product_units == 5


def test_change_vs_previous_day():
    rows = [row(PREV, "Tea", 10, 2.0), row(D, "Tea", 15, 2.0)]
    r = compute_report(rows, D)
    assert r.revenue_change.absolute == pytest.approx(10.0)
    assert r.revenue_change.percent == pytest.approx(50.0)
    assert r.units_change.absolute == 5
    assert r.units_change.percent == pytest.approx(50.0)


def test_decrease_is_negative():
    rows = [row(PREV, "Tea", 10, 2.0), row(D, "Tea", 5, 2.0)]
    r = compute_report(rows, D)
    assert r.revenue_change.percent == pytest.approx(-50.0)


def test_no_previous_day_gives_undefined_percent():
    r = compute_report([row(D, "Tea", 2, 5.0)], D)
    assert r.revenue_change.percent is None
    assert r.revenue_change.absolute == pytest.approx(10.0)


def test_day_without_sales():
    r = compute_report([row(PREV, "Tea", 4, 2.0)], D)
    assert not r.has_sales
    assert r.total_units == 0
    assert r.total_revenue == 0
    assert r.top_product is None
    assert r.revenue_change.percent == pytest.approx(-100.0)


def test_empty_rows():
    r = compute_report([], D)
    assert not r.has_sales
    assert r.revenue_change.percent is None


def test_other_days_are_ignored():
    rows = [row(date(2026, 12, 1), "Tea", 99, 99.0), row(D, "Tea", 1, 1.0)]
    r = compute_report(rows, D)
    assert r.total_units == 1


def test_top_product_tie_broken_by_revenue_then_name():
    rows = [row(D, "Cheap", 2, 1.0), row(D, "Pricey", 2, 9.0)]
    assert compute_report(rows, D).top_product == "Pricey"
    rows = [row(D, "B", 2, 1.0), row(D, "A", 2, 1.0)]
    assert compute_report(rows, D).top_product == "A"
