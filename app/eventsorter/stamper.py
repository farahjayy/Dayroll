"""Write the redated, renamed copies into one flat output folder, prove them, then stage originals.

Order of work (each step only runs if the one before succeeded):
1. copy each original into the new output folder under its new name
2. write dates with exiftool (-overwrite_original, only ever on files inside the output folder)
3. read every copy back and compare with what was intended
4. re-check every original (size, modified time, SHA-1) to prove nothing changed
5. write manifest.csv
6. move the originals into `originals-replaced/` inside the event folder (never deleted)
"""
import csv
import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .config import STAGING_FOLDER
from .scanner import MediaFile, sha1_of
from .timeline import Stamp, offset_text

Progress = Callable[[str, int, int], None]
EXIF_FORMAT = "%Y:%m:%d %H:%M:%S"
OUTPUT_SUFFIX = " - Dayroll"
MANIFEST_NAME = "manifest.csv"
FILE_TIME_ONLY_NOTE = "date stored in file time only"
PHOTO_DATE_TAGS = ("DateTimeOriginal", "CreateDate", "ModifyDate")
PHOTO_OFFSET_TAGS = ("OffsetTimeOriginal", "OffsetTimeDigitized", "OffsetTime")
VIDEO_DATE_TAGS = (
    "CreateDate", "ModifyDate", "TrackCreateDate", "TrackModifyDate", "MediaCreateDate", "MediaModifyDate",
)


class StampError(RuntimeError):
    """Something failed; originals were not moved. Message is shown to the user."""


@dataclass(frozen=True)
class StampJob:
    source: MediaFile
    stamp: Stamp
    new_name: str


@dataclass(frozen=True)
class StampReport:
    output_dir: Path
    staging_dir: Path | None
    photos: int
    videos: int
    file_time_only: tuple[str, ...] = ()


def output_folder_for(event_folder: Path) -> Path:
    """`<folder> - Dayroll` next to the event folder; `... - Dayroll 2` etc. if that already exists."""
    event_folder = Path(event_folder)
    base = event_folder.parent / f"{event_folder.name}{OUTPUT_SUFFIX}"
    candidate, n = base, 2
    while candidate.exists():
        candidate = base.with_name(f"{base.name} {n}")
        n += 1
    return candidate


def tag_args(job: StampJob) -> list[str]:
    """exiftool arguments for one file (without the file path)."""
    local = job.stamp.when
    offset = offset_text(local)
    file_date = f"{local.strftime(EXIF_FORMAT)}{offset}"
    file_tags = [f"-FileModifyDate={file_date}", f"-FileCreateDate={file_date}"]
    if job.source.kind == "video":
        utc = local.astimezone(timezone.utc).strftime(EXIF_FORMAT)
        return [f"-QuickTime:{tag}={utc}" for tag in VIDEO_DATE_TAGS] + file_tags
    stamp = local.strftime(EXIF_FORMAT)
    return (
        [f"-EXIF:{tag}={stamp}" for tag in PHOTO_DATE_TAGS]
        + [f"-EXIF:{tag}={offset}" for tag in PHOTO_OFFSET_TAGS]
        + file_tags
    )


def _run_exiftool(exiftool: str, arg_lines: list[str]) -> subprocess.CompletedProcess:
    with tempfile.NamedTemporaryFile("w", suffix=".args", delete=False, encoding="utf-8") as handle:
        handle.write("\n".join(arg_lines) + "\n")
        arg_file = handle.name
    try:
        return subprocess.run(
            [exiftool, "-charset", "filename=utf8", "-@", arg_file],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
    finally:
        os.unlink(arg_file)


def _write_dates(exiftool: str, jobs: list[StampJob], output_dir: Path) -> None:
    lines: list[str] = []
    for job in jobs:
        target = output_dir / job.new_name
        if target.parent != output_dir:  # defence in depth: never write outside the output folder
            raise StampError(f"Refusing to write outside the output folder: {job.new_name}")
        lines += ["-overwrite_original", "-q", "-m", *tag_args(job), str(target), "-execute"]
    _run_exiftool(exiftool, lines)


def _read_back(exiftool: str, paths: list[Path]) -> dict[str, dict]:
    lines = ["-json", "-G", "-EXIF:DateTimeOriginal", "-EXIF:OffsetTimeOriginal",
             "-QuickTime:CreateDate", "-QuickTime:MediaCreateDate", *[str(p) for p in paths]]
    result = _run_exiftool(exiftool, lines)
    try:
        rows = json.loads(result.stdout or "[]")
    except json.JSONDecodeError as err:
        raise StampError("Couldn't read the new files back to check them.") from err
    return {os.path.normcase(os.path.abspath(row["SourceFile"])): row for row in rows}


def _set_file_time(path: Path, local: datetime) -> None:
    os.utime(path, (local.timestamp(), local.timestamp()))


def _check_one(job: StampJob, row: dict, target: Path) -> bool:
    """True if the capture date is inside the file; False if only the file time holds it."""
    local = job.stamp.when
    if job.source.kind == "video":
        want = local.astimezone(timezone.utc).strftime(EXIF_FORMAT)
        if row.get("QuickTime:CreateDate") != want or row.get("QuickTime:MediaCreateDate") != want:
            raise StampError(f"{job.new_name}: the video date didn't save correctly. Originals were not moved.")
        in_file = True
    else:
        in_file = (row.get("EXIF:DateTimeOriginal") == local.strftime(EXIF_FORMAT)
                   and row.get("EXIF:OffsetTimeOriginal") == offset_text(local))
    if abs(target.stat().st_mtime - local.timestamp()) >= 2:
        _set_file_time(target, local)
    return in_file


def _verify_copies(exiftool: str, jobs: list[StampJob], output_dir: Path) -> list[str]:
    targets = [output_dir / job.new_name for job in jobs]
    table = _read_back(exiftool, targets)
    weak = []
    for job, target in zip(jobs, targets):
        row = table.get(os.path.normcase(os.path.abspath(target)))
        if row is None:
            raise StampError(f"{job.new_name} is missing from the output folder. Originals were not moved.")
        if not _check_one(job, row, target):
            weak.append(job.new_name)
    return weak


def _verify_originals(jobs: list[StampJob]) -> None:
    for job in jobs:
        src = job.source
        info = src.path.stat()
        unchanged = (
            info.st_size == src.size
            and abs(info.st_mtime - src.mtime.timestamp()) < 1
            and sha1_of(src.path) == src.sha1
        )
        if not unchanged:
            raise StampError(f"The original {src.name} changed during the run. Originals were not moved.")


def write_manifest(path: Path, jobs: list[StampJob], weak: set[str]) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as handle:  # BOM so Excel shows accents
        writer = csv.writer(handle)
        writer.writerow(["original_path", "new_name", "new_local_time", "offset", "group", "notes"])
        for job in jobs:
            when = job.stamp.when
            note = FILE_TIME_ONLY_NOTE if job.new_name in weak else ""
            writer.writerow([str(job.source.path), job.new_name, when.strftime("%Y-%m-%d %H:%M:%S"),
                             offset_text(when), job.stamp.group, note])


def _unique(path: Path) -> Path:
    candidate, n = path, 2
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate


def stage_originals(jobs: list[StampJob], event_folder: Path) -> Path:
    """Move originals into `<event folder>/originals-replaced/`, keeping sub-folder paths. Never deletes."""
    staging = Path(event_folder) / STAGING_FOLDER
    for job in jobs:
        relative = job.source.path.relative_to(event_folder)
        target = _unique(staging / relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(job.source.path), str(target))
    return staging


def stamp_event(
    jobs: list[StampJob], event_folder: Path, output_dir: Path, exiftool: str,
    progress: Progress | None = None, move_originals: bool = True,
) -> StampReport:
    report = progress or (lambda *_: None)
    event_folder, output_dir = Path(event_folder), Path(output_dir)
    if not jobs:
        raise StampError("There are no files to write.")
    output_dir.mkdir(parents=False, exist_ok=False)  # never reuse or overwrite an existing folder
    for done, job in enumerate(jobs, start=1):
        shutil.copy2(job.source.path, output_dir / job.new_name)
        report("Copying", done, len(jobs))
    report("Writing dates", len(jobs), len(jobs))
    _write_dates(exiftool, jobs, output_dir)
    report("Checking the new files", len(jobs), len(jobs))
    weak = _verify_copies(exiftool, jobs, output_dir)
    report("Checking your originals", len(jobs), len(jobs))
    _verify_originals(jobs)
    write_manifest(output_dir / MANIFEST_NAME, jobs, set(weak))
    staging = None
    if move_originals:
        report("Moving originals aside", len(jobs), len(jobs))
        staging = stage_originals(jobs, event_folder)
    photos = sum(1 for j in jobs if j.source.kind == "photo")
    return StampReport(output_dir, staging, photos, len(jobs) - photos, tuple(weak))
