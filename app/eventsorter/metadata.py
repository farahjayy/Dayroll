"""Read existing dates and pixel sizes with exiftool, many files per call. Read-only."""
import json
import logging
import os
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Sequence

from .dates import parse_exif_datetime

log = logging.getLogger(__name__)
BATCH_SIZE = 200


@dataclass(frozen=True)
class Metadata:
    taken: datetime | None
    width: int | None
    height: int | None


EMPTY = Metadata(None, None, None)


def _key(path: Path | str) -> str:
    return os.path.normcase(os.path.abspath(path))


def _to_int(value: object) -> int | None:
    return value if isinstance(value, int) and value > 0 else None


def _parse(entry: dict) -> Metadata:
    taken = parse_exif_datetime(entry.get("DateTimeOriginal")) or parse_exif_datetime(entry.get("CreateDate"))
    return Metadata(taken, _to_int(entry.get("ImageWidth")), _to_int(entry.get("ImageHeight")))


def _run_batch(exiftool: str, paths: Sequence[Path]) -> list[dict]:
    args = [
        exiftool, "-charset", "filename=utf8", "-json", "-q", "-q",
        # Video dates are stored in UTC; show them in local time like photo EXIF.
        "-api", "QuickTimeUTC=1",
        "-DateTimeOriginal", "-CreateDate", "-ImageWidth#", "-ImageHeight#",
        "-@", "-",
    ]
    result = subprocess.run(
        args, input="\n".join(str(p) for p in paths), capture_output=True, encoding="utf-8"
    )
    if not result.stdout.strip():
        log.warning("exiftool returned no data (exit %s): %s", result.returncode, result.stderr.strip())
        return []
    return json.loads(result.stdout)


def read_metadata(exiftool: str, paths: Sequence[Path]) -> dict[str, Metadata]:
    """Map each path (normalized with `_key`) to what exiftool found. Missing files map to EMPTY."""
    found: dict[str, Metadata] = {}
    for start in range(0, len(paths), BATCH_SIZE):
        batch = [p.resolve() for p in paths[start : start + BATCH_SIZE]]
        for entry in _run_batch(exiftool, batch):
            found[_key(entry["SourceFile"])] = _parse(entry)
    return {_key(p): found.get(_key(p.resolve()), EMPTY) for p in paths}


def metadata_for(table: dict[str, Metadata], path: Path) -> Metadata:
    return table.get(_key(path), EMPTY)
