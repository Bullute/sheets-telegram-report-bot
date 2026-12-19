"""Read sales rows from Google Sheets and turn them into SaleRow objects."""
from __future__ import annotations

import time
from datetime import date, datetime

import gspread
import requests
from google.auth.exceptions import GoogleAuthError

from .auth import SCOPES, load_oauth_credentials
from .config import Settings
from .exceptions import SheetConnectionError, SheetEmptyError, SheetFormatError
from .logger import get_logger
from .report import SaleRow

log = get_logger(__name__)

_FALLBACK_DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%m/%d/%Y")
_RETRIES = 3


# ---------------------------------------------------------------- parsing
def parse_date(value: str, preferred_format: str) -> date:
    value = value.strip()
    for fmt in (preferred_format, *_FALLBACK_DATE_FORMATS):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unrecognised date: {value!r}")


def parse_number(value: str) -> float:
    """Parse '12.50', '12,50', '1,234.50', '$12.50' or '1.234,50'."""
    s = "".join(ch for ch in str(value).strip() if ch.isdigit() or ch in ".,-")
    if not s or s in {"-", ".", ","}:
        raise ValueError(f"not a number: {value!r}")
    if "," in s and "." in s:
        # whichever separator comes last is the decimal one
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    return float(s)


def parse_rows(values: list[list[str]], settings: Settings) -> list[SaleRow]:
    """Convert raw sheet values (header + rows) into SaleRow objects.

    Malformed rows are skipped with a warning; structural problems raise.
    """
    if not values or not any(cell.strip() for cell in values[0]):
        raise SheetEmptyError("The worksheet is empty (no header row).")

    header = [h.strip() for h in values[0]]
    wanted = {
        "date": settings.col_date,
        "product": settings.col_product,
        "qty": settings.col_qty,
        "unit_price": settings.col_unit_price,
    }
    missing = [name for name in wanted.values() if name not in header]
    if missing:
        raise SheetFormatError(
            f"Column(s) not found in header: {', '.join(missing)}. "
            f"Found: {', '.join(h for h in header if h)}. "
            "Check the COL_* settings in .env."
        )
    idx = {key: header.index(name) for key, name in wanted.items()}
    cust_idx = header.index(settings.col_customer) if settings.col_customer in header else None

    def cell(row: list[str], i: int | None) -> str:
        return row[i].strip() if i is not None and i < len(row) else ""

    rows: list[SaleRow] = []
    data_rows = 0
    for line_no, raw in enumerate(values[1:], start=2):
        if not any(c.strip() for c in raw):
            continue  # blank line
        data_rows += 1
        try:
            qty = parse_number(cell(raw, idx["qty"]))
            price = parse_number(cell(raw, idx["unit_price"]))
            product = cell(raw, idx["product"])
            if not product:
                raise ValueError("empty product")
            if qty < 0 or price < 0:
                raise ValueError("negative qty or price")
            rows.append(SaleRow(
                day=parse_date(cell(raw, idx["date"]), settings.date_format),
                product=product,
                qty=int(round(qty)),
                unit_price=price,
                customer=cell(raw, cust_idx),
            ))
        except ValueError as exc:
            log.warning("Skipping row %d: %s", line_no, exc)

    if data_rows == 0:
        raise SheetEmptyError("The worksheet has a header but no data rows.")
    if not rows:
        raise SheetEmptyError("No valid data rows found (all rows were malformed).")
    skipped = data_rows - len(rows)
    if skipped:
        log.warning("%d of %d data rows were skipped", skipped, data_rows)
    return rows


# ---------------------------------------------------------------- Google I/O
def _is_transient(exc: Exception) -> bool:
    if isinstance(exc, (requests.exceptions.ConnectionError, requests.exceptions.Timeout)):
        return True
    if isinstance(exc, gspread.exceptions.APIError):
        return exc.response.status_code in {429, 500, 502, 503, 504}
    return False


def _with_retry(func):
    """Run func, retrying transient network / quota errors with backoff."""
    for attempt in range(1, _RETRIES + 1):
        try:
            return func()
        except Exception as exc:  # noqa: BLE001 - re-raised below if not transient
            if not _is_transient(exc) or attempt == _RETRIES:
                raise
            wait = 2 ** attempt
            log.warning("Transient error (%s); retry %d/%d in %ds",
                        type(exc).__name__, attempt, _RETRIES - 1, wait)
            time.sleep(wait)


def _authorize(settings: Settings) -> gspread.Client:
    if settings.auth_mode == "oauth":
        return gspread.authorize(load_oauth_credentials(settings))
    return gspread.service_account(
        filename=str(settings.google_credentials_path), scopes=SCOPES
    )


def open_worksheet(settings: Settings, create_if_missing: bool = False):
    """Authenticate and return the configured worksheet."""
    try:
        client = _authorize(settings)
        spreadsheet = _with_retry(lambda: client.open_by_key(settings.google_sheet_id))
        try:
            return spreadsheet.worksheet(settings.worksheet_name)
        except gspread.WorksheetNotFound:
            if create_if_missing:
                log.info("Creating worksheet %r", settings.worksheet_name)
                return spreadsheet.add_worksheet(settings.worksheet_name, rows=200, cols=10)
            titles = ", ".join(w.title for w in spreadsheet.worksheets())
            raise SheetConnectionError(
                f"Worksheet {settings.worksheet_name!r} not found. Tabs in this sheet: {titles}"
            ) from None
    except SheetConnectionError:
        raise
    except gspread.SpreadsheetNotFound as exc:
        raise SheetConnectionError(
            "Spreadsheet not found. Check GOOGLE_SHEET_ID and that the sheet is "
            "shared with the service account's client_email."
        ) from exc
    except gspread.exceptions.APIError as exc:
        status = exc.response.status_code
        hint = {
            403: "Permission denied - share the sheet with the service account (Editor).",
            404: "Spreadsheet not found - check GOOGLE_SHEET_ID.",
            429: "Google API quota exceeded - try again in a minute.",
        }.get(status, "Google API error.")
        raise SheetConnectionError(f"{hint} (HTTP {status})") from exc
    except (requests.exceptions.RequestException, OSError) as exc:
        raise SheetConnectionError(f"Network problem while reaching Google: {exc}") from exc
    except (GoogleAuthError, ValueError) as exc:
        raise SheetConnectionError(
            f"Could not authenticate with the service-account key: {exc}"
        ) from exc


def fetch_rows(settings: Settings) -> list[SaleRow]:
    """Read the worksheet and return validated sales rows."""
    log.info("Reading worksheet %r", settings.worksheet_name)
    ws = open_worksheet(settings)
    try:
        values = _with_retry(ws.get_all_values)
    except (gspread.exceptions.APIError, requests.exceptions.RequestException) as exc:
        raise SheetConnectionError(f"Failed to read the worksheet: {exc}") from exc
    rows = parse_rows(values, settings)
    log.info("Loaded %d valid rows", len(rows))
    return rows
