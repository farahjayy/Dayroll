"""App-wide settings in one place. Nothing here is user data."""
import os
import sys
from pathlib import Path

APP_NAME = "Dayroll"
DEFAULT_TIMEZONE = "Asia/Kuala_Lumpur"
THUMB_SIZE = 512
THUMB_QUALITY = 85

IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"})
VIDEO_EXTENSIONS = frozenset({".mp4", ".mov", ".m4v", ".3gp"})

# Folders Dayroll itself creates next to the user's photos; never scanned as input.
STAGING_FOLDER = "originals-replaced"
SYSTEM_FILES = frozenset({"thumbs.db", "desktop.ini", ".ds_store"})


def data_dir() -> Path:
    """Per-user folder for caches and session files, outside the repo and the photo folders."""
    override = os.environ.get("DAYROLL_DATA_DIR")  # used by the tests to stay in a temp folder
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / APP_NAME


def thumbs_dir() -> Path:
    return data_dir() / "cache" / "thumbs"
