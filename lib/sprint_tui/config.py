from pathlib import Path
import datetime


HOME = Path.home()
TARGET_FILE = HOME / ".sprint_target"
RETRO_FILE = HOME / ".task" / ".sprint_retrospective.md"
DOCS_DIR = HOME / ".task" / ".sprint_docs"
DEFAULT_TARGET = 7


def get_target():
    try:
        value = TARGET_FILE.read_text().strip().split()[0]
        return int(value)
    except (OSError, ValueError, IndexError):
        return DEFAULT_TARGET


def set_target(points):
    TARGET_FILE.write_text(f"{int(points)}\n")


def get_saturday_sow():
    today = datetime.date.today()
    days_back = (today.weekday() - 5) % 7
    start = today - datetime.timedelta(days=days_back)
    return start.strftime("%Y-%m-%dT00:00:00")


def daily_check_flag():
    return Path(f"/tmp/.sprint_daily_checked_{datetime.date.today():%Y-%m-%d}")


def mark_daily_checked():
    try:
        daily_check_flag().touch()
    except OSError:
        pass
