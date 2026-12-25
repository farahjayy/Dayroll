"""Shared fixtures: a synthetic event folder built fresh in a temp dir. Never real photos."""
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from eventsorter.tools import find_exiftool, find_ffmpeg


@pytest.fixture(autouse=True)
def private_data_dir(tmp_path_factory, monkeypatch) -> Path:
    """Sessions, thumbnails and caches go to a temp folder, never the real app data folder."""
    folder = tmp_path_factory.mktemp("dayroll-data")
    monkeypatch.setenv("DAYROLL_DATA_DIR", str(folder))
    return folder


@pytest.fixture(scope="session")
def exiftool() -> str:
    path = find_exiftool()
    if path is None:
        pytest.skip("exiftool not installed")
    return path


@pytest.fixture(scope="session")
def ffmpeg() -> str:
    path = find_ffmpeg()
    if path is None:
        pytest.skip("ffmpeg not installed")
    return path


def make_jpeg(path: Path, color=(240, 120, 90), size=(800, 600)) -> Path:
    Image.new("RGB", size, color).save(path, "JPEG")
    return path


def set_exif_date(exiftool: str, path: Path, value: str) -> None:
    # Only ever used on files the test itself just created in tmp_path.
    subprocess.run(
        [exiftool, "-q", "-overwrite_original", f"-DateTimeOriginal={value}", str(path)],
        check=True,
    )


def make_video(ffmpeg: str, path: Path, seconds: int = 2) -> Path:
    subprocess.run(
        [
            ffmpeg, "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"testsrc=size=640x360:rate=10:duration={seconds}",
            "-pix_fmt", "yuv420p", str(path),
        ],
        check=True,
    )
    return path


@pytest.fixture
def event_folder(tmp_path: Path, exiftool: str) -> Path:
    folder = tmp_path / "Cafe hangout"
    folder.mkdir()
    exif_photo = make_jpeg(folder / "DSC0001.jpg")
    set_exif_date(exiftool, exif_photo, "2026:12:13 14:30:00")
    make_jpeg(folder / "IMG_20261213_151500.jpg", color=(90, 180, 120))
    make_jpeg(folder / "IMG-20261213-WA0007.jpg", color=(120, 140, 230))
    Image.new("RGB", (400, 400), (250, 220, 90)).save(folder / "random name.png")
    (folder / "notes.txt").write_text("not media")
    (folder / ".hidden.jpg").write_bytes(b"x")
    (folder / "nested").mkdir()
    make_jpeg(folder / "nested" / "IMG_20261213_160000.jpg")
    return folder
