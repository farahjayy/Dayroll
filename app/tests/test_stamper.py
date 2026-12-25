"""Round-trip tests: real exiftool on synthetic files in a temp folder. Never real photos."""
import csv
import json
import subprocess
from datetime import date, time, timezone
from pathlib import Path

import pillow_heif
import pytest
from PIL import Image

from conftest import make_jpeg, make_video
from eventsorter.scanner import scan_folder, sha1_of
from eventsorter.stamper import (
    MANIFEST_NAME, StampError, StampJob, output_folder_for, stamp_event, tag_args,
)
from eventsorter.timeline import GroupPlan, Slot, file_name, plan_timeline

pillow_heif.register_heif_opener()
TZ = "Asia/Kuala_Lumpur"
DAY = date(2026, 12, 13)
EXIF = "%Y:%m:%d %H:%M:%S"


def read_tags(exiftool, path, *tags, utc=False):
    cmd = [exiftool, "-json", "-G", *(["-api", "QuickTimeUTC=1"] if utc else []), *tags, str(path)]
    return json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)[0]


@pytest.fixture
def mixed_folder(tmp_path, ffmpeg):
    folder = tmp_path / "Cafe hangout"
    folder.mkdir()
    make_jpeg(folder / "IMG-20261213-WA0001.jpg")
    Image.new("RGB", (300, 200), (10, 200, 90)).save(folder / "sticker.png")
    Image.new("RGB", (320, 240), (200, 30, 90)).save(folder / "phone.heic", "HEIF")
    make_video(ffmpeg, folder / "VID-20261213-WA0002.mp4")
    return folder


def build_jobs(files, slot=Slot(DAY, time(14, 30), time(14, 33))):
    by_id = {f.name: f for f in files}
    stamps, _ = plan_timeline([GroupPlan("Cafe", slot, tuple(by_id))], TZ)
    return [StampJob(by_id[s.file_id], s, file_name(s, "cafe", len(stamps), by_id[s.file_id].path.suffix))
            for s in stamps]


def fingerprints(folder: Path) -> dict:
    return {p.name: (p.stat().st_size, sha1_of(p)) for p in folder.iterdir() if p.is_file()}


def test_output_folder_sits_next_to_event_folder_and_never_reuses_one(tmp_path):
    event = tmp_path / "Trip"
    event.mkdir()
    assert output_folder_for(event) == tmp_path / "Trip - Dayroll"
    (tmp_path / "Trip - Dayroll").mkdir()
    assert output_folder_for(event) == tmp_path / "Trip - Dayroll 2"


def test_video_tags_are_utc_and_photo_tags_carry_the_offset(mixed_folder, exiftool):
    jobs = {j.source.kind: j for j in build_jobs(scan_folder(mixed_folder, exiftool))}
    video = jobs["video"]
    utc = video.stamp.when.astimezone(timezone.utc)
    assert utc.hour == video.stamp.when.hour - 8  # 14:3x local at +08:00 is 06:3x UTC
    assert f"-QuickTime:CreateDate={utc.strftime(EXIF)}" in tag_args(video)
    assert "-EXIF:OffsetTimeOriginal=+08:00" in tag_args(jobs["photo"])


def test_stamp_writes_flat_verified_copies_and_stages_originals(mixed_folder, exiftool):
    before = fingerprints(mixed_folder)
    jobs = build_jobs(scan_folder(mixed_folder, exiftool))
    out = output_folder_for(mixed_folder)

    report = stamp_event(jobs, mixed_folder, out, exiftool)

    # One flat folder: only files, no sub-folders.
    assert all(p.is_file() for p in out.iterdir())
    assert sorted(p.name for p in out.iterdir() if p.name != MANIFEST_NAME) == sorted(j.new_name for j in jobs)
    assert (report.photos, report.videos) == (3, 1)

    # Photos: local time plus +08:00 inside the file (JPG, PNG and HEIC alike).
    for job in (j for j in jobs if j.source.kind == "photo"):
        tags = read_tags(exiftool, out / job.new_name, "-EXIF:DateTimeOriginal", "-EXIF:OffsetTimeOriginal")
        assert tags["EXIF:DateTimeOriginal"] == job.stamp.when.strftime(EXIF), job.source.name
        assert tags["EXIF:OffsetTimeOriginal"] == "+08:00", job.source.name
    assert report.file_time_only == ()

    # Video: stored in UTC; a reader that knows QuickTime is UTC shows our local time back.
    video = next(j for j in jobs if j.source.kind == "video")
    raw = read_tags(exiftool, out / video.new_name, "-QuickTime:CreateDate")
    assert raw["QuickTime:CreateDate"] == video.stamp.when.astimezone(timezone.utc).strftime(EXIF)
    local = read_tags(exiftool, out / video.new_name, "-QuickTime:CreateDate", utc=True)
    assert local["QuickTime:CreateDate"] == video.stamp.when.strftime(EXIF) + "+08:00"

    # File modified times follow the capture time, so name / date / modified all sort the same.
    by_name = sorted(p for p in out.iterdir() if p.name != MANIFEST_NAME)
    assert by_name == sorted(by_name, key=lambda p: p.stat().st_mtime)

    # Originals: moved (never deleted) into originals-replaced, byte-for-byte unchanged.
    staged = mixed_folder / "originals-replaced"
    assert report.staging_dir == staged
    assert fingerprints(staged) == before
    assert not any(p.is_file() for p in mixed_folder.iterdir())


def test_manifest_lists_every_file(mixed_folder, exiftool):
    jobs = build_jobs(scan_folder(mixed_folder, exiftool))
    out = output_folder_for(mixed_folder)
    stamp_event(jobs, mixed_folder, out, exiftool, move_originals=False)
    with (out / MANIFEST_NAME).open(encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    assert [r["new_name"] for r in rows] == [j.new_name for j in jobs]
    assert {r["offset"] for r in rows} == {"+08:00"}
    assert {r["group"] for r in rows} == {"Cafe"}
    # Without staging, the originals stay exactly where they were.
    assert len([p for p in mixed_folder.iterdir() if p.is_file()]) == 4


def test_existing_output_folder_is_never_reused(mixed_folder, exiftool, tmp_path):
    out = tmp_path / "taken"
    out.mkdir()
    with pytest.raises(FileExistsError):
        stamp_event(build_jobs(scan_folder(mixed_folder, exiftool)), mixed_folder, out, exiftool)


def test_nothing_is_moved_when_an_original_changed_mid_run(tmp_path, exiftool):
    folder = tmp_path / "Ev"
    folder.mkdir()
    make_jpeg(folder / "a.jpg")
    files = scan_folder(folder, exiftool)
    (folder / "a.jpg").write_bytes((folder / "a.jpg").read_bytes() + b"tampered")
    with pytest.raises(StampError, match="changed"):
        stamp_event(build_jobs(files), folder, output_folder_for(folder), exiftool)
    assert (folder / "a.jpg").is_file() and not (folder / "originals-replaced").exists()


def test_empty_job_list_is_refused(tmp_path, exiftool):
    with pytest.raises(StampError):
        stamp_event([], tmp_path, tmp_path / "out", exiftool)


def test_nested_originals_keep_their_sub_folder_when_staged(tmp_path, exiftool):
    folder = tmp_path / "Ev"
    (folder / "phone").mkdir(parents=True)
    make_jpeg(folder / "phone" / "a.jpg")
    files = scan_folder(folder, exiftool, recursive=True)
    stamp_event(build_jobs(files), folder, output_folder_for(folder), exiftool)
    assert (folder / "originals-replaced" / "phone" / "a.jpg").is_file()
