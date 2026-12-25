"""Cheap picture fingerprints computed from thumbnails: dHash and a basic look-alike vector.

Used for near-duplicate detection, and for similarity grouping when the AI model isn't installed.
"""
from pathlib import Path

import numpy as np
from PIL import Image

DHASH_SIZE = 8
GRID_LONG_SIDE = 40
HIST_BINS = 4
TINY_SIDE = 16


def dhash(image: Image.Image) -> int:
    """64-bit difference hash: compares each pixel with its right neighbour on a 9x8 grey grid."""
    grey = image.convert("L").resize((DHASH_SIZE + 1, DHASH_SIZE), Image.Resampling.LANCZOS)
    pixels = np.asarray(grey, dtype=np.int16)
    bits = (pixels[:, 1:] > pixels[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def grey_grid(image: Image.Image) -> np.ndarray:
    """Small grey picture (long side 40 px) used for the crop/screenshot check."""
    w, h = image.size
    scale = GRID_LONG_SIDE / max(w, h)
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    return np.asarray(image.convert("L").resize(size, Image.Resampling.BILINEAR), dtype=np.float32)


def basic_vector(image: Image.Image) -> np.ndarray:
    """Unit vector mixing colour mood and rough layout. A weak stand-in for the AI model."""
    rgb = image.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR)
    pixels = np.asarray(rgb, dtype=np.int32) * HIST_BINS // 256
    codes = pixels[..., 0] * HIST_BINS * HIST_BINS + pixels[..., 1] * HIST_BINS + pixels[..., 2]
    hist = np.sqrt(np.bincount(codes.ravel(), minlength=HIST_BINS ** 3).astype(np.float32))
    hist /= np.linalg.norm(hist) or 1.0
    tiny = np.asarray(image.convert("L").resize((TINY_SIDE, TINY_SIDE), Image.Resampling.BILINEAR), np.float32)
    tiny = (tiny - tiny.mean()) / (tiny.std() or 1.0)
    tiny /= np.linalg.norm(tiny) or 1.0
    vector = np.concatenate([hist * 0.7, tiny.ravel() * 0.3])
    return vector / (np.linalg.norm(vector) or 1.0)


def fingerprint(thumb: Path) -> tuple[int, np.ndarray]:
    with Image.open(thumb) as im:
        im.load()
        return dhash(im), basic_vector(im)
