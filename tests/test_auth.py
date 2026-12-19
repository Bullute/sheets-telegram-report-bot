from types import SimpleNamespace

import pytest
from google.auth.exceptions import RefreshError

from report_bot import auth, cli
from report_bot.config import load_settings
from report_bot.exceptions import ConfigError, SheetConnectionError


@pytest.fixture
def settings(monkeypatch, tmp_path):
    monkeypatch.setattr("report_bot.config.load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    monkeypatch.setenv("GOOGLE_SHEET_ID", "abc")
    monkeypatch.setenv("GOOGLE_AUTH_MODE", "oauth")
    monkeypatch.setenv("GOOGLE_OAUTH_TOKEN_PATH", str(tmp_path / "token.json"))
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_PATH", str(tmp_path / "client.json"))
    return load_settings()  # oauth mode must not require a service-account file


def test_invalid_auth_mode(monkeypatch):
    monkeypatch.setattr("report_bot.config.load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    monkeypatch.setenv("GOOGLE_AUTH_MODE", "magic")
    with pytest.raises(ConfigError, match="GOOGLE_AUTH_MODE"):
        load_settings(require_google=False)


def test_default_mode_is_service_account(monkeypatch):
    monkeypatch.setattr("report_bot.config.load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("GOOGLE_AUTH_MODE", raising=False)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    assert load_settings(require_google=False).auth_mode == "service_account"


def test_missing_token_tells_user_to_run_auth(settings):
    with pytest.raises(SheetConnectionError, match="main.py auth"):
        auth.load_oauth_credentials(settings)


def test_corrupt_token_file(settings):
    settings.oauth_token_path.write_text("{not json", encoding="utf-8")
    with pytest.raises(SheetConnectionError, match="invalid"):
        auth.load_oauth_credentials(settings)


def _fake_creds(valid, refresh_token="r", refresh_error=None):
    calls = SimpleNamespace(refreshed=False)

    class Creds:
        def __init__(self):
            self.valid = valid
            self.refresh_token = refresh_token

        def refresh(self, request):
            if refresh_error:
                raise refresh_error
            calls.refreshed = True
            self.valid = True

        def to_json(self):
            return '{"refreshed": true}'
    return Creds(), calls


def _patch_load(monkeypatch, creds):
    monkeypatch.setattr(auth.Credentials, "from_authorized_user_file",
                        classmethod(lambda cls, *a, **k: creds))


def test_valid_token_is_returned_as_is(settings, monkeypatch):
    settings.oauth_token_path.write_text("{}", encoding="utf-8")
    creds, calls = _fake_creds(valid=True)
    _patch_load(monkeypatch, creds)
    assert auth.load_oauth_credentials(settings) is creds
    assert not calls.refreshed


def test_expired_token_is_refreshed_and_saved(settings, monkeypatch):
    settings.oauth_token_path.write_text("{}", encoding="utf-8")
    creds, calls = _fake_creds(valid=False)
    _patch_load(monkeypatch, creds)
    auth.load_oauth_credentials(settings)
    assert calls.refreshed
    assert "refreshed" in settings.oauth_token_path.read_text(encoding="utf-8")


def test_revoked_token_gives_reauth_hint(settings, monkeypatch):
    settings.oauth_token_path.write_text("{}", encoding="utf-8")
    creds, _ = _fake_creds(valid=False, refresh_error=RefreshError("invalid_grant"))
    _patch_load(monkeypatch, creds)
    with pytest.raises(SheetConnectionError, match="revoked.*main.py auth"):
        auth.load_oauth_credentials(settings)


def test_no_refresh_token(settings, monkeypatch):
    settings.oauth_token_path.write_text("{}", encoding="utf-8")
    creds, _ = _fake_creds(valid=False, refresh_token=None)
    _patch_load(monkeypatch, creds)
    with pytest.raises(SheetConnectionError, match="refresh token"):
        auth.load_oauth_credentials(settings)


def test_run_flow_requires_client_file(settings):
    with pytest.raises(SheetConnectionError, match="client file not found"):
        auth.run_oauth_flow(settings)


def test_auth_command_refuses_in_service_account_mode(monkeypatch):
    monkeypatch.setattr("report_bot.config.load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("GOOGLE_AUTH_MODE", "service_account")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    assert cli.cmd_auth(load_settings(require_google=False)) == 1
