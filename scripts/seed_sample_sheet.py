"""Fill the configured worksheet with demo sales data.

Usage:  python scripts/seed_sample_sheet.py [--force]
Refuses to overwrite a non-empty worksheet unless --force is given.
"""
import argparse
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from report_bot.config import load_settings  # noqa: E402
from report_bot.exceptions import ReportBotError  # noqa: E402
from report_bot.logger import get_logger, setup_logging  # noqa: E402
from report_bot.sheets import open_worksheet  # noqa: E402

PRODUCTS = {  # a small coffee shop
    "Espresso": 3.0, "Latte": 4.5, "Cappuccino": 4.2, "Croissant": 2.8,
    "Cheesecake": 5.5, "Iced Tea": 3.2, "Sandwich": 6.9,
}
CUSTOMERS = ["Acme Corp", "Jane Doe", "Blue Door Cafe", "Mark Stone", "Lena Fischer",
             "Walk-in", "Orbit Studio", "Sam Rivera"]
DAYS = 14


def build_rows(settings, today):
    rng = random.Random(42)  # deterministic demo data
    rows = []
    for offset in range(DAYS, -1, -1):
        day = today - timedelta(days=offset)
        for _ in range(rng.randint(4, 9)):
            product = rng.choice(list(PRODUCTS))
            rows.append([day.strftime("%Y-%m-%d"), product, rng.randint(1, 6),
                         PRODUCTS[product], rng.choice(CUSTOMERS)])
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="overwrite existing data")
    args = parser.parse_args()

    try:
        settings = load_settings(require_telegram=False)
        setup_logging(settings.log_level)
        log = get_logger("seed")
        ws = open_worksheet(settings, create_if_missing=True)
        has_data = any(c.strip() for row in ws.get_all_values() for c in row)
        if has_data and not args.force:
            log.error("Worksheet %r is not empty. Use --force to overwrite.", ws.title)
            return 1
        header = [settings.col_date, settings.col_product, settings.col_qty,
                  settings.col_unit_price, settings.col_customer]
        today = datetime.now(settings.timezone).date()
        rows = build_rows(settings, today)
        ws.clear()
        # RAW keeps dates as plain ISO text regardless of the sheet's locale
        ws.update([header, *rows], "A1", value_input_option="RAW")
        ws.format("A1:E1", {"textFormat": {"bold": True}})
        ws.freeze(rows=1)
        log.info("Wrote %d demo rows (%s to %s)", len(rows),
                 rows[0][0], rows[-1][0])
        return 0
    except ReportBotError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
