# Sheets → Telegram Report Bot

A small, production-minded Python bot that reads sales data from a **Google Sheet**, builds a **daily summary** (units, revenue, best seller, change vs. the previous day) and delivers it to **Telegram** — automatically every morning and on demand with `/report`.

<p align="center">
  <img src="docs/screenshots/report.png" alt="Daily sales report in Telegram" width="420">
</p>

## Features

- **Daily summary** – total orders, units sold, revenue, top-selling product and day-over-day change (amount and %).
- **Scheduled delivery** – runs every day at a time you choose via Windows Task Scheduler (one-command setup).
- **On-demand reports** – send `/report` (or `/rapor`) to the bot and get the latest numbers instantly.
- **Configurable column mapping** – your sheet's headers don't have to match mine; map them in `.env` (`COL_DATE`, `COL_PRODUCT`, …).
- **Two Google auth modes** – service account (recommended for servers) or OAuth sign-in with your own Google account, for organizations that block service-account keys.
- **Secure by default** – secrets live in `.env` / `credentials/` (git-ignored); the bot only answers your own chat ID; tokens are never logged.
- **Resilient** – clear errors for an empty sheet, missing columns, wrong sheet ID, missing permissions, quota limits and network drops; transient failures are retried; malformed rows are skipped and logged instead of crashing the run.
- **Locale-tolerant parsing** – understands `12.50`, `12,50`, `1,234.50`, `$7` and dates like `2026-12-18` or `18.12.2026`.
- **Tested** – calculation, parsing, formatting, Telegram client and bot handlers are covered by unit tests (no network needed).

## How it works

```
Google Sheet ──► sheets.py ──► report.py ──► formatter.py ──► Telegram
 (gspread)       parse rows    calculate      HTML message    (python-telegram-bot)
                                  ▲
      Task Scheduler (daily) ─────┤  python main.py send
      Telegram /report ───────────┘  python main.py bot
```

## Expected sheet layout

| Date       | Product  | Qty | Unit Price | Customer  |
|------------|----------|-----|------------|-----------|
| 2026-12-18 | Latte    | 2   | 4.50       | Jane Doe  |
| 2026-12-18 | Croissant| 3   | 2.80       | Acme Corp |

Header names can be changed in `.env`. The `Customer` column is optional.

## Setup

### 1. Clone and create a virtual environment

```powershell
git clone https://github.com/Bullute/sheets-telegram-report-bot.git
cd sheets-telegram-report-bot
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

### 2. Google service account

1. Open the [Google Cloud Console](https://console.cloud.google.com) and create a project.
2. **APIs & Services → Library**: enable **Google Sheets API** (and **Google Drive API**).
3. **APIs & Services → Credentials → Create credentials → Service account**. Give it a name, skip the optional steps.
4. Open the service account → **Keys → Add key → Create new key → JSON**. Save the file as `credentials/service_account.json`.
   > If key creation is blocked by the organization policy `iam.disableServiceAccountKeyCreation`, either have an organization admin set that policy to *Not enforced* for the project (they need the *Organization Policy Administrator* role), or use the [OAuth alternative](#alternative-google-oauth-no-service-account-key) below.
5. Copy the `client_email` from the JSON file. In your Google Sheet click **Share** and give that address **Viewer** access (**Editor** if you also want to run the demo seed script).
6. Copy the sheet ID from its URL: `https://docs.google.com/spreadsheets/d/<SHEET_ID>/edit` and put it in `.env` as `GOOGLE_SHEET_ID`.

#### Alternative: Google OAuth (no service-account key)

Use this when service-account keys are blocked or you prefer to read sheets as yourself. The bot then accesses exactly the sheets your Google account can open, so no sharing step is needed.

1. In the Cloud Console enable the **Google Sheets API** for your project.
2. **APIs & Services → OAuth consent screen**: pick **Internal** if you have a Google Workspace / Cloud organization, otherwise **External**. Fill in the app name and your email.
   > External apps left in *Testing* status have tokens that expire after **7 days**. Click **Publish app** (an unverified personal app is fine) to avoid re-authenticating weekly.
3. **Credentials → Create credentials → OAuth client ID → Application type: Desktop app**. Download the JSON and save it as `credentials/oauth_client.json`.
4. In `.env` set `GOOGLE_AUTH_MODE=oauth` (and `GOOGLE_SHEET_ID`).
5. Sign in once. A browser opens, you approve access, and a token is stored in `credentials/oauth_token.json`:

   ```powershell
   python main.py auth
   ```

Scheduled runs reuse and silently refresh that token. If it is ever revoked or expires, the bot tells you to run `python main.py auth` again.

### 3. Telegram bot (BotFather)

1. In Telegram, open [@BotFather](https://t.me/BotFather) and send `/newbot`. Choose a name and a username ending in `bot`.
2. Copy the token into `.env` as `TELEGRAM_BOT_TOKEN`.
3. Open your new bot and press **Start** (a bot cannot message you before that).
4. Get your chat ID by messaging [@userinfobot](https://t.me/userinfobot) and put it in `.env` as `TELEGRAM_CHAT_ID`.

### 4. (Optional) Fill the sheet with demo data

```powershell
python scripts/seed_sample_sheet.py
```

It writes ~two weeks of coffee-shop sales and refuses to overwrite a non-empty sheet unless you pass `--force`.

## Usage

```powershell
python main.py preview   # print the report in the console, send nothing
python main.py send      # build the report and send it to Telegram once
python main.py bot       # listen for /report and /rapor commands (Ctrl+C to stop)
python main.py auth      # one-time Google sign-in (only for GOOGLE_AUTH_MODE=oauth)
```

Bot commands: `/report` or `/rapor` – report now · `/help` – show help.

### Daily schedule (Windows)

```powershell
.\scripts\register_task.ps1              # every day at 09:00
.\scripts\register_task.ps1 -Time 18:30  # custom time
.\scripts\register_task.ps1 -Remove      # remove the task
```

The task runs `python main.py send` from the project's virtual environment. If the PC was off at the scheduled time it runs as soon as the PC is back on. If a run fails you receive a Telegram notice and the details are in `logs/bot.log`.

The scheduled job and the `/report` listener are independent: the daily report works even if the bot process isn't running. Keep `python main.py bot` running (e.g. in a terminal or as a startup task) if you want instant `/report` replies.

## Configuration

All settings live in `.env` (see [`.env.example`](.env.example)).

| Variable | Default | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | – | Token from BotFather |
| `TELEGRAM_CHAT_ID` | – | The only chat the bot answers / sends to |
| `GOOGLE_AUTH_MODE` | `service_account` | `service_account` or `oauth` |
| `GOOGLE_CREDENTIALS_PATH` | `credentials/service_account.json` | Service-account key file |
| `GOOGLE_OAUTH_CLIENT_PATH` | `credentials/oauth_client.json` | OAuth Desktop-app client file (oauth mode) |
| `GOOGLE_OAUTH_TOKEN_PATH` | `credentials/oauth_token.json` | Where the OAuth token is stored (oauth mode) |
| `GOOGLE_SHEET_ID` | – | Spreadsheet ID from its URL |
| `GOOGLE_WORKSHEET_NAME` | `Sales` | Tab to read |
| `COL_DATE` / `COL_PRODUCT` / `COL_QTY` / `COL_UNIT_PRICE` / `COL_CUSTOMER` | `Date` / `Product` / `Qty` / `Unit Price` / `Customer` | Header names in your sheet |
| `REPORT_DAY` | `yesterday` | Which day to summarise: `yesterday` or `today` |
| `TIMEZONE` | `Europe/Istanbul` | Used to decide what "today" is |
| `CURRENCY_SYMBOL` | `$` | Shown before amounts |
| `DATE_FORMAT` | `%Y-%m-%d` | Preferred date format in the sheet |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |

## Tests

```powershell
pytest
```

## Project structure

```
sheets-telegram-report-bot/
├── main.py                    # CLI entry point (bot | send | preview | auth)
├── src/report_bot/
│   ├── config.py              # .env loading and validation
│   ├── logger.py              # console + rotating file logging
│   ├── exceptions.py          # explicit error types
│   ├── auth.py                # Google OAuth sign-in and token refresh
│   ├── sheets.py              # Google Sheets access and row parsing
│   ├── report.py              # pure calculation logic (no I/O)
│   ├── formatter.py           # Telegram message formatting
│   ├── telegram_client.py     # sending with retries and clear errors
│   ├── service.py             # sheet → report → message pipeline
│   ├── bot.py                 # /report and /rapor handlers, chat-ID check
│   └── cli.py                 # command-line commands
├── scripts/
│   ├── register_task.ps1      # Windows Task Scheduler setup
│   └── seed_sample_sheet.py   # demo data generator
├── tests/                     # pytest suite
├── docs/screenshots/          # README images
├── .env.example               # configuration template
└── requirements.txt
```

## Security notes

- `.env` and everything in `credentials/` are git-ignored. Never commit them.
- The service account only sees sheets explicitly shared with it. Prefer **Viewer** access in production. In OAuth mode the token grants access to your own sheets, so keep `credentials/` private.
- If a key leaks, delete it in the Cloud Console (Keys tab) and create a new one; revoke a bot token with `/revoke` in BotFather.

## Tech stack

Python 3.11+ · [gspread](https://github.com/burnash/gspread) · [python-telegram-bot](https://python-telegram-bot.org) · python-dotenv · pytest

---

Need something similar for your business — Google Sheets automation, Telegram notifications or custom reports? This project is a template I adapt to client needs.
