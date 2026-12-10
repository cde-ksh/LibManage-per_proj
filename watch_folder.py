import argparse
import logging
import time
from pathlib import Path

from backend.main import organize

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

DEFAULT_WATCH_DIR = Path.home() / "Desktop" / "LibManage_Inbox"
IGNORED_SUFFIXES = {".crdownload", ".part", ".download", ".tmp"}


def is_ready_file(path: Path) -> bool:
    """Return True if path is a visible, non-temporary regular file."""
    if not path.is_file():
        return False
    if path.name.startswith("."):
        return False
    if path.suffix.lower() in IGNORED_SUFFIXES:
        return False
    return True


def wait_until_stable(path: Path, delay: float = 0.2) -> bool:
    """Return True if path still exists and its size is stable after delay."""
    try:
        size_before = path.stat().st_size
        time.sleep(delay)
        if not path.exists():
            return False
        return path.stat().st_size == size_before
    except OSError:
        return False


def process_inbox(watch_dir: Path) -> list[Path]:
    """Organize all ready files currently in watch_dir."""
    moved_files: list[Path] = []
    for item in sorted(watch_dir.iterdir()):
        if not is_ready_file(item) or not wait_until_stable(item):
            continue
        try:
            dest = organize(item)
            logger.info("Moved '%s' -> '%s'", item.name, dest)
            moved_files.append(dest)
        except Exception as exc:
            logger.error("Failed to organize '%s': %s", item.name, exc)
    return moved_files


def watch(watch_dir: Path = DEFAULT_WATCH_DIR, poll_interval: float = 2.0) -> None:
    """Continuously watch watch_dir and organize newly added files."""
    watch_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Watching '%s' (press Ctrl+C to stop)...", watch_dir)

    try:
        while True:
            process_inbox(watch_dir)
            time.sleep(poll_interval)
    except KeyboardInterrupt:
        logger.info("Stopped watching '%s'.", watch_dir)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Watch a folder and automatically organize files with LibManage."
    )
    parser.add_argument(
        "--watch-dir",
        type=Path,
        default=DEFAULT_WATCH_DIR,
        help=f"Folder to watch (default: {DEFAULT_WATCH_DIR})",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=2.0,
        help="Polling interval in seconds (default: 2.0)",
    )
    args = parser.parse_args()
    watch(args.watch_dir, args.interval)


if __name__ == "__main__":
    main()
