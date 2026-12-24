import hashlib
from datetime import datetime
from pathlib import Path

from eventsorter.dates import DateSource
from eventsorter.scanner import list_media, scan_folder

from conftest import make_video


def _fingerprint(folder: Path) -> dict:
    return {
        p.relative_to(folder): (p.stat().st_size, p.stat().st_mtime_ns, hashlib.sha1(p.read_bytes()).hexdigest())
        for p in folder.rglob("*")
        if p.is_file()
    }


def test_list_media_skips_non_media_hidden_and_subfolders(event_folder):
    names = [p.name for p in list_media(event_folder)]
    assert names == ["DSC0001.jpg", "IMG-20261213-WA0007.jpg", "IMG_20261213_151500.jpg", "random name.png"]


def test_list_media_recursive_includes_nested(event_folder):
    names = [p.name for p in list_media(event_folder, recursive=True)]
    assert "IMG_20261213_160000.jpg" in names


def test_list_media_skips_dayroll_staging_folder(event_folder):
    staging = event_folder / "originals-replaced"
    staging.mkdir()
    (staging / "IMG_20261213_170000.jpg").write_bytes(b"old")
    names = [p.name for p in list_media(event_folder, recursive=True)]
    assert "IMG_20261213_170000.jpg" not in names


def test_scan_reads_dates_and_confidence(event_folder, exiftool):
    files = {f.name: f for f in scan_folder(event_folder, exiftool)}

    assert files["DSC0001.jpg"].date_source is DateSource.EXIF
    assert files["DSC0001.jpg"].best_date == datetime(2026, 12, 13, 14, 30)

    assert files["IMG_20261213_151500.jpg"].date_source is DateSource.FILENAME_WITH_TIME
    assert files["IMG-20261213-WA0007.jpg"].date_source is DateSource.FILENAME_DATE_ONLY
    assert files["random name.png"].date_source is DateSource.FILE_MTIME


def test_scan_records_size_sha1_and_dimensions(event_folder, exiftool):
    files = {f.name: f for f in scan_folder(event_folder, exiftool)}
    photo = files["DSC0001.jpg"]
    raw = (event_folder / "DSC0001.jpg").read_bytes()
    assert photo.kind == "photo"
    assert photo.size == len(raw)
    assert photo.sha1 == hashlib.sha1(raw).hexdigest()
    assert (photo.width, photo.height) == (800, 600)
    assert (files["random name.png"].width, files["random name.png"].height) == (400, 400)


def test_scan_never_changes_originals(event_folder, exiftool):
    before = _fingerprint(event_folder)
    scan_folder(event_folder, exiftool, recursive=True)
    assert _fingerprint(event_folder) == before


def test_scan_handles_video(tmp_path, exiftool, ffmpeg):
    folder = tmp_path / "vids"
    folder.mkdir()
    make_video(ffmpeg, folder / "VID-20261213-WA0002.mp4")
    [video] = scan_folder(folder, exiftool)
    assert video.kind == "video"
    assert (video.width, video.height) == (640, 360)
    # ffmpeg writes no real capture date, so the WhatsApp name wins over a zero QuickTime date
    assert video.date_source is DateSource.FILENAME_DATE_ONLY


def test_scan_reports_progress(event_folder, exiftool):
    seen = []
    scan_folder(event_folder, exiftool, progress=lambda done, total: seen.append((done, total)))
    assert seen[-1] == (4, 4)
