"""Turn a DailyReport into a Telegram HTML message."""
from __future__ import annotations

from html import escape

from .report import Change, DailyReport


def _money(amount: float, symbol: str) -> str:
    return f"{symbol}{amount:,.2f}"


def _arrow(value: float) -> str:
    if value > 0:
        return "▲"
    if value < 0:
        return "▼"
    return "▬"


def _change_line(label: str, change: Change, money_symbol: str | None) -> str:
    """e.g. 'Revenue: ▼ $31.70 (-27.8%)'."""
    amount = abs(change.absolute)
    shown = _money(amount, money_symbol) if money_symbol else f"{amount:,.0f}"
    if change.percent is None:
        pct = "new" if change.absolute > 0 else "n/a"
    else:
        pct = f"{change.percent:+.1f}%"
    return f"{label}: {_arrow(change.absolute)} {shown} ({pct})"


def format_report(report: DailyReport, currency: str = "$") -> str:
    d = report.day
    prev = report.previous_day
    lines = [
        "📊 <b>Daily Sales Report</b>",
        f"📅 {d.strftime('%A, %d %b %Y')}",
        "",
    ]
    if not report.has_sales:
        lines.append("😴 No sales recorded for this day.")
        if report.previous_revenue > 0:
            lines.append(f"Previous day ({prev.strftime('%d %b')}): "
                         f"{_money(report.previous_revenue, currency)}")
        return "\n".join(lines)

    lines += [
        f"🛒 Orders: <b>{report.order_count}</b>",
        f"📦 Units sold: <b>{report.total_units:,}</b>",
        f"💰 Revenue: <b>{_money(report.total_revenue, currency)}</b>",
        f"🏆 Top product: <b>{escape(report.top_product or '-')}</b> "
        f"({report.top_product_units} units)",
        "",
        f"📈 <b>vs. previous day</b> ({prev.strftime('%d %b')})",
        _change_line("Revenue", report.revenue_change, currency),
        _change_line("Units", report.units_change, None),
    ]
    return "\n".join(lines)


def format_error(message: str) -> str:
    return f"⚠️ <b>Report failed</b>\n{escape(message)}"
