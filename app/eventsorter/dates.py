"""Work out when a file was taken, and how much to trust that answer."""
import re
from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum

MIN_YEAR, MAX_YEAR = 1990, 2100


class DateSource(str, Enum):
    """Where a date came from, strongest first."""

    EXIF = "exif"
    FILENAME_WITH_TIME = "filename-with-time"
    FILENAME_DATE_ONLY = "filename-date-only"
    FILE_MTIME = "file-mtime"

    @property
    def is_weak(self) -> bool:
        # WhatsApp names and file times record when a photo was received, not taken.
        return self in (DateSource.FILENAME_DATE_ONLY, DateSource.FILE_MTIME)


@dataclass(frozen=True)
class ParsedName:
    value: date | datetime
    has_time: bool


_WHATSAPP = re.compile(r"^(?:IMG|VID)-(\d{8})-WA\d+", re.IGNORECASE)
# IMG_20261213_143000, PXL_20261213_143000123 (ms suffix), 20261213_143000, Screenshot_20261213-143000
_DATE_TIME = re.compile(r"(?<!\d)(\d{8})[_-](\d{6})(?!\d{4})")


def _to_date(digits: str) -> date | None:
    try:
        parsed = datetime.strptime(digits, "%Y%m%d").date()
    except ValueError:
        return None
    return parsed if MIN_YEAR <= parsed.year <= MAX_YEAR else None


def _to_datetime(day: str, clock: str) -> datetime | None:
    if _to_date(day) is None:
        return None
    try:
        return datetime.strptime(day + clock, "%Y%m%d%H%M%S")
    except ValueError:
        return None


def parse_filename_date(name: str) -> ParsedName | None:
    stem = name.rsplit(".", 1)[0]
    whatsapp = _WHATSAPP.match(stem)
    if whatsapp:
        day = _to_date(whatsapp.group(1))
        return ParsedName(day, has_time=False) if day else None
    match = _DATE_TIME.search(stem)
    if match:
        moment = _to_datetime(match.group(1), match.group(2))
        if moment:
            return ParsedName(moment, has_time=True)
    return None


def parse_exif_datetime(raw: str | None) -> datetime | None:
    """exiftool date text like '2026:12:13 14:30:00', optionally with sub-seconds or an offset."""
    if not raw or raw.startswith("0000"):
        return None
    try:
        return datetime.strptime(raw[:19], "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None


def best_date(
    exif: datetime | None, from_name: ParsedName | None, mtime: datetime
) -> tuple[datetime, DateSource]:
    if exif is not None:
        return exif, DateSource.EXIF
    if from_name is not None and from_name.has_time:
        return from_name.value, DateSource.FILENAME_WITH_TIME
    if from_name is not None:
        day = from_name.value
        return datetime(day.year, day.month, day.day), DateSource.FILENAME_DATE_ONLY
    return mtime, DateSource.FILE_MTIME
