from datetime import date, datetime

import pytest

from eventsorter.dates import DateSource, best_date, parse_exif_datetime, parse_filename_date


@pytest.mark.parametrize(
    "name, expected",
    [
        ("IMG_20261213_143000.jpg", datetime(2026, 12, 13, 14, 30, 0)),
        ("PXL_20261213_143000123.jpg", datetime(2026, 12, 13, 14, 30, 0)),
        ("20261213_143000.mp4", datetime(2026, 12, 13, 14, 30, 0)),
        ("Screenshot_20261213-143000.png", datetime(2026, 12, 13, 14, 30, 0)),
        ("Screenshot_20261213-143000_WhatsApp.jpg", datetime(2026, 12, 13, 14, 30, 0)),
    ],
)
def test_filename_with_time(name, expected):
    parsed = parse_filename_date(name)
    assert parsed is not None
    assert parsed.has_time is True
    assert parsed.value == expected


@pytest.mark.parametrize(
    "name, expected",
    [
        ("IMG-20261213-WA0007.jpg", date(2026, 12, 13)),
        ("VID-20261213-WA0012.mp4", date(2026, 12, 13)),
        ("img-20261213-wa0001.jpeg", date(2026, 12, 13)),
    ],
)
def test_whatsapp_name_is_date_only(name, expected):
    parsed = parse_filename_date(name)
    assert parsed is not None
    assert parsed.has_time is False
    assert parsed.value == expected


@pytest.mark.parametrize(
    "name",
    [
        "holiday.jpg",
        "IMG_1234.JPG",
        "IMG_20261399_143000.jpg",  # month 13 is not a date
        "IMG_20261213_256000.jpg",  # hour 25 is not a time
        "IMG_18001213_143000.jpg",  # implausible year
        "photo_123456789012345.jpg",  # random digits
    ],
)
def test_no_date_in_name(name):
    assert parse_filename_date(name) is None


def test_parse_exif_datetime_variants():
    assert parse_exif_datetime("2026:12:13 14:30:00") == datetime(2026, 12, 13, 14, 30)
    assert parse_exif_datetime("2026:12:13 14:30:00+08:00") == datetime(2026, 12, 13, 14, 30)
    assert parse_exif_datetime("2026:12:13 14:30:00.123") == datetime(2026, 12, 13, 14, 30)
    assert parse_exif_datetime("0000:00:00 00:00:00") is None
    assert parse_exif_datetime("") is None
    assert parse_exif_datetime(None) is None


MTIME = datetime(2026, 12, 20, 9, 0, 0)


def test_best_date_prefers_exif():
    value, source = best_date(
        exif=datetime(2026, 12, 13, 14, 30),
        from_name=parse_filename_date("IMG_20261201_100000.jpg"),
        mtime=MTIME,
    )
    assert source is DateSource.EXIF
    assert value == datetime(2026, 12, 13, 14, 30)


def test_best_date_filename_with_time_beats_mtime():
    value, source = best_date(None, parse_filename_date("IMG_20261213_143000.jpg"), MTIME)
    assert source is DateSource.FILENAME_WITH_TIME
    assert value == datetime(2026, 12, 13, 14, 30)


def test_best_date_whatsapp_is_date_only():
    value, source = best_date(None, parse_filename_date("IMG-20261213-WA0001.jpg"), MTIME)
    assert source is DateSource.FILENAME_DATE_ONLY
    assert value == datetime(2026, 12, 13, 0, 0)


def test_best_date_falls_back_to_mtime():
    value, source = best_date(None, None, MTIME)
    assert source is DateSource.FILE_MTIME
    assert value == MTIME


def test_weak_sources():
    assert DateSource.EXIF.is_weak is False
    assert DateSource.FILENAME_WITH_TIME.is_weak is False
    assert DateSource.FILENAME_DATE_ONLY.is_weak is True
    assert DateSource.FILE_MTIME.is_weak is True
