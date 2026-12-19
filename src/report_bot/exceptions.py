"""Custom exceptions so callers can handle each failure mode explicitly."""


class ReportBotError(Exception):
    """Base class for all bot errors."""


class ConfigError(ReportBotError):
    """Missing or invalid configuration."""


class SheetConnectionError(ReportBotError):
    """Could not authenticate with or reach Google Sheets."""


class SheetEmptyError(ReportBotError):
    """The worksheet has no usable data rows."""


class SheetFormatError(ReportBotError):
    """Expected columns are missing from the worksheet header."""


class TelegramSendError(ReportBotError):
    """Message could not be delivered to Telegram."""
