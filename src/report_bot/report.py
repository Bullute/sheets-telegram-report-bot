"""Pure report calculation. No I/O, no Google, no Telegram."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class SaleRow:
    day: date
    product: str
    qty: int
    unit_price: float
    customer: str = ""

    @property
    def revenue(self) -> float:
        return self.qty * self.unit_price


@dataclass(frozen=True)
class Change:
    """Difference versus the previous day."""
    absolute: float
    percent: float | None  # None when the previous value was 0 (undefined)


@dataclass(frozen=True)
class DailyReport:
    day: date
    total_units: int
    total_revenue: float
    order_count: int
    top_product: str | None
    top_product_units: int
    units_change: Change
    revenue_change: Change
    previous_day: date
    previous_revenue: float

    @property
    def has_sales(self) -> bool:
        return self.order_count > 0


def _change(current: float, previous: float) -> Change:
    diff = current - previous
    pct = None if previous == 0 else diff / previous * 100
    return Change(absolute=diff, percent=pct)


def _top_product(rows: list[SaleRow]) -> tuple[str | None, int]:
    """Best seller by units; ties broken by revenue, then name (deterministic)."""
    units: dict[str, int] = defaultdict(int)
    revenue: dict[str, float] = defaultdict(float)
    for r in rows:
        units[r.product] += r.qty
        revenue[r.product] += r.revenue
    if not units:
        return None, 0
    best = min(units, key=lambda p: (-units[p], -revenue[p], p))
    return best, units[best]


def compute_report(rows: list[SaleRow], target_day: date) -> DailyReport:
    """Summarise `target_day` and compare it with the day before."""
    prev_day = target_day - timedelta(days=1)
    today_rows = [r for r in rows if r.day == target_day]
    prev_rows = [r for r in rows if r.day == prev_day]

    total_units = sum(r.qty for r in today_rows)
    total_revenue = sum(r.revenue for r in today_rows)
    prev_units = sum(r.qty for r in prev_rows)
    prev_revenue = sum(r.revenue for r in prev_rows)
    top, top_units = _top_product(today_rows)

    return DailyReport(
        day=target_day,
        total_units=total_units,
        total_revenue=total_revenue,
        order_count=len(today_rows),
        top_product=top,
        top_product_units=top_units,
        units_change=_change(total_units, prev_units),
        revenue_change=_change(total_revenue, prev_revenue),
        previous_day=prev_day,
        previous_revenue=prev_revenue,
    )
