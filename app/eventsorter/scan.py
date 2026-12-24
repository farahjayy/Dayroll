"""Try the scanner from a terminal:  python -m eventsorter.scan "D:\\Photos\\Cafe hangout"

Read-only: lists what Dayroll sees in the folder and builds thumbnails in the app cache.
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

from .config import thumbs_dir
from .scanner import MediaFile, scan_folder
from .thumbs import make_thumbnail
from .tools import exiftool_install_help, find_exiftool, find_ffmpeg


def _count(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def _row(media: MediaFile, has_thumb: bool) -> str:
    weak = "  <- weak date" if media.date_source.is_weak else ""
    size = f"{media.width}x{media.height}" if media.width else "?"
    thumb = "thumb" if has_thumb else "placeholder"
    return f"{media.name[:42]:<42} {media.kind:<5} {media.best_date:%Y-%m-%d %H:%M:%S}  {media.date_source.value:<18} {size:<10} {thumb}{weak}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan an event folder (read-only).")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--recursive", action="store_true", help="include sub-folders")
    args = parser.parse_args(argv)

    exiftool = find_exiftool()
    if exiftool is None:
        print("exiftool not found. " + exiftool_install_help())
        return 2
    if not args.folder.is_dir():
        print(f"Not a folder: {args.folder}")
        return 2

    ffmpeg = find_ffmpeg()
    files = scan_folder(args.folder, exiftool, recursive=args.recursive)
    for media in files:
        print(_row(media, make_thumbnail(media, thumbs_dir(), ffmpeg) is not None))

    kinds = Counter(f.kind for f in files)
    weak = sum(f.date_source.is_weak for f in files)
    print(f"\n{_count(len(files), 'file')}: {_count(kinds['photo'], 'photo')}, "
          f"{_count(kinds['video'], 'video')}, {weak} with a weak date.")
    print(f"Thumbnails cached in {thumbs_dir()}. Nothing in your folder was changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
