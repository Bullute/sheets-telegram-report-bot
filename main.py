"""Entry point:  python main.py bot | send | preview"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from report_bot.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
