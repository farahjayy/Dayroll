"""Small JPEG previews, cached by SHA-1 in the app's own cache folder (never the photo folder)."""
import logging
import subprocess
from pathlib import Path

import pillow_heif
from PIL import Image, ImageOps, UnidentifiedImageError

from .config import THUMB_QUALITY, THUMB_SIZE
from .scanner import MediaFile

pillow_heif.register_heif_opener()
log = logging.getLogger(__name__)


def _photo_thumb(source: Path, target: Path) -> bool:
    try:
        with Image.open(source) as im:
            im = ImageOps.exif_transpose(im)
            im.thumbnail((THUMB_SIZE, THUMB_SIZE))
            im.convert("RGB").save(target, "JPEG", quality=THUMB_QUALITY)
        return True
    except (UnidentifiedImageError, OSError, ValueError) as err:
        log.warning("No preview for %s: %s", source.name, err)
        return False


def _video_thumb(ffmpeg: str, source: Path, target: Path) -> bool:
    scale = f"scale={THUMB_SIZE}:{THUMB_SIZE}:force_original_aspect_ratio=decrease"
    # Try 1 s in (skips black first frames); very short clips fall back to the first frame.
    for offset in ("1", "0"):
        subprocess.run(
            [ffmpeg, "-loglevel", "error", "-y", "-ss", offset, "-i", str(source),
             "-frames:v", "1", "-vf", scale, "-f", "image2", "-c:v", "mjpeg", str(target)],
            capture_output=True,
        )
        if target.is_file() and target.stat().st_size > 0:
            return True
    log.warning("No video preview for %s", source.name)
    return False


def make_thumbnail(media: MediaFile, cache_dir: Path, ffmpeg: str | None = None) -> Path | None:
    """Return the cached thumbnail path, or None when a placeholder card should be shown."""
    target = Path(cache_dir) / f"{media.sha1}.jpg"
    if target.is_file():
        return target
    if media.kind == "video" and ffmpeg is None:
        return None
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part.jpg")
    if media.kind == "video":
        made = _video_thumb(ffmpeg, media.path, partial)
    else:
        made = _photo_thumb(media.path, partial)
    if not made:
        partial.unlink(missing_ok=True)
        return None
    partial.replace(target)
    return target
