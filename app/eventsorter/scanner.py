"""Scan an event folder: which media files are there and what we know about each. Never writes."""
import hashlib
import os
import stat
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from .config import IMAGE_EXTENSIONS, STAGING_FOLDER, SYSTEM_FILES, VIDEO_EXTENSIONS
from .dates import DateSource, ParsedName, best_date, parse_filename_date
from .metadata import metadata_for, read_metadata

Progress = Callable[[int, int], None]
_HASH_CHUNK = 1024 * 1024


@dataclass(frozen=True)
class MediaFile:
    path: Path
    name: str
    kind: str  # "photo" or "video"
    size: int
    sha1: str
    width: int | None
    height: int | None
    mtime: datetime
    exif_date: datetime | None
    name_date: ParsedName | None
    best_date: datetime
    date_source: DateSource


def _kind(path: Path) -> str | None:
    ext = path.suffix.lower()
    if ext in IMAGE_EXTENSIONS:
        return "photo"
    if ext in VIDEO_EXTENSIONS:
        return "video"
    return None


def _is_hidden(path: Path) -> bool:
    if path.name.startswith(".") or path.name.lower() in SYSTEM_FILES:
        return True
    attrs = getattr(os.stat(path), "st_file_attributes", 0)  # Windows only
    return bool(attrs & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM)) if attrs else False


def list_media(folder: Path, recursive: bool = False) -> list[Path]:
    pattern = folder.rglob("*") if recursive else folder.iterdir()
    found = [
        p
        for p in pattern
        if p.is_file()
        and _kind(p)
        and not _is_hidden(p)
        and STAGING_FOLDER not in p.relative_to(folder).parts
    ]
    return sorted(found, key=lambda p: str(p.relative_to(folder)).lower())


def sha1_of(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as handle:
        while chunk := handle.read(_HASH_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def _describe(path: Path, meta_table: dict) -> MediaFile:
    info = path.stat()
    meta = metadata_for(meta_table, path)
    mtime = datetime.fromtimestamp(info.st_mtime)
    name_date = parse_filename_date(path.name)
    when, source = best_date(meta.taken, name_date, mtime)
    return MediaFile(
        path=path, name=path.name, kind=_kind(path), size=info.st_size, sha1=sha1_of(path),
        width=meta.width, height=meta.height, mtime=mtime, exif_date=meta.taken,
        name_date=name_date, best_date=when, date_source=source,
    )


def scan_folder(
    folder: Path, exiftool: str, recursive: bool = False, progress: Progress | None = None
) -> list[MediaFile]:
    paths = list_media(Path(folder), recursive)
    meta_table = read_metadata(exiftool, paths)
    files = []
    for done, path in enumerate(paths, start=1):
        files.append(_describe(path, meta_table))
        if progress:
            progress(done, len(paths))
    return files
