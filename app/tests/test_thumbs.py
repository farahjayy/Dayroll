from pathlib import Path

from PIL import Image

from eventsorter.scanner import scan_folder
from eventsorter.thumbs import make_thumbnail

from conftest import make_jpeg, make_video


def test_photo_thumbnail_is_cached_and_small(tmp_path, exiftool):
    folder = tmp_path / "ev"
    folder.mkdir()
    make_jpeg(folder / "big.jpg", size=(2000, 1000))
    cache = tmp_path / "cache"
    [media] = scan_folder(folder, exiftool)

    thumb = make_thumbnail(media, cache)
    assert thumb == cache / f"{media.sha1}.jpg"
    with Image.open(thumb) as im:
        assert im.size == (512, 256)

    first_mtime = thumb.stat().st_mtime_ns
    assert make_thumbnail(media, cache) == thumb
    assert thumb.stat().st_mtime_ns == first_mtime  # reused, not regenerated


def test_thumbnail_never_written_into_photo_folder(tmp_path, exiftool):
    folder = tmp_path / "ev"
    folder.mkdir()
    make_jpeg(folder / "a.jpg")
    [media] = scan_folder(folder, exiftool)
    make_thumbnail(media, tmp_path / "cache")
    assert [p.name for p in folder.iterdir()] == ["a.jpg"]


def test_video_thumbnail_uses_ffmpeg(tmp_path, exiftool, ffmpeg):
    folder = tmp_path / "ev"
    folder.mkdir()
    make_video(ffmpeg, folder / "clip.mp4")
    [media] = scan_folder(folder, exiftool)
    thumb = make_thumbnail(media, tmp_path / "cache", ffmpeg=ffmpeg)
    assert thumb is not None
    with Image.open(thumb) as im:
        assert im.size == (512, 288)


def test_video_without_ffmpeg_gives_placeholder(tmp_path, exiftool, ffmpeg):
    folder = tmp_path / "ev"
    folder.mkdir()
    make_video(ffmpeg, folder / "clip.mp4")
    [media] = scan_folder(folder, exiftool)
    assert make_thumbnail(media, tmp_path / "cache", ffmpeg=None) is None


def test_broken_image_gives_none(tmp_path, exiftool):
    folder = tmp_path / "ev"
    folder.mkdir()
    Path(folder / "broken.jpg").write_bytes(b"not really a jpeg")
    [media] = scan_folder(folder, exiftool)
    assert make_thumbnail(media, tmp_path / "cache") is None
