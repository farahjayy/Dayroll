"""Locate the external tools Dayroll relies on: exiftool (required) and ffmpeg (optional)."""
import os
import shutil
import sys
from pathlib import Path

# winget installs exiftool here, and terminals opened before the install don't see it on PATH yet.
_WINDOWS_EXIFTOOL = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "ExifTool" / "ExifTool.exe"

INSTALL_HELP = {
    "win32": "Install it with:  winget install OliverBetz.ExifTool   then restart Dayroll.",
    "darwin": "Install it with:  brew install exiftool   then restart Dayroll.",
}


def find_exiftool() -> str | None:
    found = shutil.which("exiftool")
    if found:
        return found
    if sys.platform == "win32" and _WINDOWS_EXIFTOOL.is_file():
        return str(_WINDOWS_EXIFTOOL)
    return None


def find_ffmpeg() -> str | None:
    return shutil.which("ffmpeg")


def exiftool_install_help() -> str:
    return INSTALL_HELP.get(sys.platform, "Install exiftool from https://exiftool.org then restart Dayroll.")
