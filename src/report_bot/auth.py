"""Google OAuth (user sign-in) as an alternative to service-account keys.

Useful when an organization policy blocks service-account key creation.
`python main.py auth` runs the browser consent flow once and stores a token;
scheduled runs then reuse (and silently refresh) that token without a browser.
"""
from __future__ import annotations

from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from .config import Settings
from .exceptions import SheetConnectionError
from .logger import get_logger

log = get_logger(__name__)

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
_REAUTH_HINT = "Run `python main.py auth` to sign in again."


def _save_token(creds: Credentials, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(creds.to_json(), encoding="utf-8")


def load_oauth_credentials(settings: Settings) -> Credentials:
    """Load the stored token (never opens a browser). Refreshes it if needed."""
    token_path = settings.oauth_token_path
    if not token_path.is_file():
        raise SheetConnectionError(
            f"OAuth token not found at {token_path}. Run `python main.py auth` first."
        )
    try:
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    except (ValueError, KeyError) as exc:
        raise SheetConnectionError(
            f"OAuth token file is invalid ({exc}). {_REAUTH_HINT}"
        ) from exc

    if creds.valid:
        return creds
    if not creds.refresh_token:
        raise SheetConnectionError(f"OAuth token has no refresh token. {_REAUTH_HINT}")
    try:
        creds.refresh(Request())
    except RefreshError as exc:
        raise SheetConnectionError(
            f"OAuth token expired or was revoked ({exc}). {_REAUTH_HINT}"
        ) from exc
    _save_token(creds, token_path)
    log.info("OAuth token refreshed")
    return creds


def run_oauth_flow(settings: Settings) -> Path:
    """Interactive one-time sign-in. Opens the browser and saves the token."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    client_path = settings.oauth_client_path
    if not client_path.is_file():
        raise SheetConnectionError(
            f"OAuth client file not found: {client_path}. Download the Desktop-app "
            "client JSON from Google Cloud Console (see README) and save it there."
        )
    try:
        flow = InstalledAppFlow.from_client_secrets_file(str(client_path), SCOPES)
    except (ValueError, KeyError) as exc:
        raise SheetConnectionError(f"OAuth client file is invalid: {exc}") from exc
    creds = flow.run_local_server(port=0, prompt="consent")
    _save_token(creds, settings.oauth_token_path)
    log.info("OAuth token saved to %s", settings.oauth_token_path)
    return settings.oauth_token_path
