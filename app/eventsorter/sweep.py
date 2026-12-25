"""PhotoSweep: swipe photos into keep/ delete/ maybe/, and Dedupe Mode. Same rules as v1:

- every swipe is a real move into a sub-folder of the chosen folder, instantly; nothing is deleted
- `delete/` is staging only; the user empties it themselves
- state lives in memory for this run only (no database); the folders on disk are the real result
"""
import io
import secrets
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pillow_heif
from PIL import Image, ImageOps, UnidentifiedImageError

from .config import IMAGE_EXTENSIONS, THUMB_QUALITY, THUMB_SIZE, VIDEO_EXTENSIONS, thumbs_dir
from .features import dhash, grey_grid, hamming
from .scanner import _is_hidden, sha1_of

pillow_heif.register_heif_opener()

TARGETS = ("keep", "delete", "maybe")
BATCH_SIZE = 200
UNDO_LIMIT = 500
DHASH_THRESHOLD = 10
CROP_ASPECT_TOLERANCE = 0.15
CROP_MIN_AREA = 0.5
CROP_SLIDE_X = 0.08
CROP_DIFF_MAX = 14.0
TIER_RANK = {"exact": 3, "high": 2, "possible": 1}
BROWSER_UNFRIENDLY = frozenset({".heic", ".heif"})


class SweepError(ValueError):
    """Message is safe to show the user."""


def _media_in(folder: Path, kinds=IMAGE_EXTENSIONS | VIDEO_EXTENSIONS) -> list[Path]:
    """Direct children only, so keep/ delete/ maybe/ from earlier runs are skipped automatically."""
    found = (p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in kinds and not _is_hidden(p))
    return sorted(found, key=lambda p: p.name.lower())


def unique_target(path: Path) -> Path:
    candidate, n = path, 2
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate


def move_into(path: Path, sub_folder: str) -> Path:
    target_dir = path.parent / sub_folder
    target_dir.mkdir(exist_ok=True)
    target = unique_target(target_dir / path.name)
    shutil.move(str(path), str(target))
    return target


@dataclass
class SortSession:
    id: str
    folder: Path
    files: list[Path]
    undo: list[tuple[int, Path]] = field(default_factory=list)  # (index, where it went)
    placed: dict[int, str] = field(default_factory=dict)

    def summary(self) -> dict:
        return {
            "id": self.id, "folder": str(self.folder), "batch": BATCH_SIZE,
            "files": [{"index": i, "name": p.name, "video": p.suffix.lower() in VIDEO_EXTENSIONS}
                      for i, p in enumerate(self.files)],
            "placed": {str(k): v for k, v in self.placed.items()},
        }

    def path_of(self, index: int) -> Path:
        if not 0 <= index < len(self.files):
            raise SweepError("That photo isn't in this folder.")
        return self.files[index]

    def move(self, index: int, target: str) -> dict:
        if target not in TARGETS:
            raise SweepError("Unknown choice.")
        if index in self.placed:
            raise SweepError("That photo was already sorted. Undo first to change it.")
        source = self.path_of(index)
        if not source.is_file():
            raise SweepError(f"{source.name} isn't there any more.")
        moved = move_into(source, target)
        self.files[index] = moved
        self.placed[index] = target
        self.undo.append((index, moved))
        del self.undo[:-UNDO_LIMIT]
        return {"index": index, "target": target, "remaining": len(self.files) - len(self.placed)}

    def undo_last(self) -> dict:
        if not self.undo:
            raise SweepError("Nothing to undo.")
        index, moved = self.undo.pop()
        back = unique_target(self.folder / moved.name)
        shutil.move(str(moved), str(back))
        self.files[index] = back
        self.placed.pop(index, None)
        return {"index": index, "remaining": len(self.files) - len(self.placed)}


def open_sort(folder: str) -> SortSession:
    root = Path(folder or "")
    if not folder or not root.is_dir():
        raise SweepError("That folder doesn't exist.")
    files = _media_in(root)
    if not files:
        raise SweepError("No photos or videos were found directly in that folder.")
    return SortSession(secrets.token_hex(8), root.resolve(), files)


def display_image(path: Path, long_side: int = 2048) -> bytes | None:
    """JPEG bytes for formats a browser can't show (HEIC). None for formats it can show directly."""
    if path.suffix.lower() not in BROWSER_UNFRIENDLY:
        return None
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        im.thumbnail((long_side, long_side))
        buffer = io.BytesIO()
        im.convert("RGB").save(buffer, "JPEG", quality=88)
        return buffer.getvalue()


# ---------------------------------------------------------------- Dedupe Mode


@dataclass(frozen=True)
class DedupeItem:
    id: str
    path: Path
    sha1: str
    width: int | None
    height: int | None
    dhash: int | None
    grid: np.ndarray | None = field(default=None, compare=False, repr=False)


@dataclass
class DedupeSession:
    id: str
    folders: list[Path]
    items: dict[str, DedupeItem] = field(default_factory=dict)
    groups: list[dict] = field(default_factory=list)


def describe_for_dedupe(index: int, path: Path) -> DedupeItem:
    sha1 = sha1_of(path)
    try:
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            width, height = im.size
            im.thumbnail((THUMB_SIZE, THUMB_SIZE))
            rgb = im.convert("RGB")
        thumb = thumbs_dir() / f"{sha1}.jpg"
        if not thumb.is_file():
            thumb.parent.mkdir(parents=True, exist_ok=True)
            rgb.save(thumb, "JPEG", quality=THUMB_QUALITY)
        return DedupeItem(f"d{index:05d}", path, sha1, width, height, dhash(rgb), grey_grid(rgb))
    except (UnidentifiedImageError, OSError, ValueError):
        return DedupeItem(f"d{index:05d}", path, sha1, None, None, None)  # exact-match layer only


def _could_be_crop(a: DedupeItem, b: DedupeItem) -> bool:
    if a.width is None or b.width is None or a.grid is None or b.grid is None:
        return False
    small, large = sorted((a, b), key=lambda it: it.width * it.height)
    if small.width > large.width or small.height > large.height:
        return False
    ratio_small, ratio_large = small.width / small.height, large.width / large.height
    if abs(ratio_small - ratio_large) / ratio_large > CROP_ASPECT_TOLERANCE:
        return False
    if small.width * small.height < CROP_MIN_AREA * large.width * large.height:
        return False
    return best_offset_diff(small, large) <= CROP_DIFF_MAX


def best_offset_diff(small: DedupeItem, large: DedupeItem) -> float:
    """Slide the smaller picture over the larger (same pixel scale) and return the best mean difference."""
    scale = large.grid.shape[1] / large.width  # grid pixels per real pixel
    sw, sh = max(1, round(small.width * scale)), max(1, round(small.height * scale))
    small_grid = np.asarray(Image.fromarray(small.grid).resize((sw, sh), Image.Resampling.BILINEAR), np.float32)
    big = large.grid
    max_dy, max_dx = big.shape[0] - sh, big.shape[1] - sw
    if max_dy < 0 or max_dx < 0:
        return float("inf")
    slide = max(1, round(big.shape[1] * CROP_SLIDE_X))
    centre = max_dx // 2
    best = float("inf")
    for dy in range(max_dy + 1):
        for dx in range(max(0, centre - slide), min(max_dx, centre + slide) + 1):
            best = min(best, float(np.abs(big[dy:dy + sh, dx:dx + sw] - small_grid).mean()))
    return best


def find_dupe_groups(items: list[DedupeItem]) -> list[dict]:
    parent = {it.id: it.id for it in items}
    tier: dict[str, int] = {}

    def root(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def link(a: DedupeItem, b: DedupeItem, name: str) -> None:
        parent[root(a.id)] = root(b.id)
        for it in (a, b):
            tier[it.id] = max(tier.get(it.id, 0), TIER_RANK[name])

    for i, a in enumerate(items):
        for b in items[i + 1:]:
            if a.sha1 == b.sha1:
                link(a, b, "exact")
            elif a.dhash is not None and b.dhash is not None and hamming(a.dhash, b.dhash) <= DHASH_THRESHOLD:
                link(a, b, "high")
            elif root(a.id) != root(b.id) and _could_be_crop(a, b):
                link(a, b, "possible")
    buckets: dict[str, list[DedupeItem]] = {}
    for it in items:
        buckets.setdefault(root(it.id), []).append(it)
    names = {v: k for k, v in TIER_RANK.items()}
    groups = []
    for members in (m for m in buckets.values() if len(m) > 1):
        sized = [m for m in members if m.width]
        keep = max(sized, key=lambda m: m.width * m.height) if sized else members[0]
        groups.append({
            "suggested": keep.id,
            "items": [{"id": m.id, "name": m.path.name, "sha1": m.sha1, "width": m.width, "height": m.height,
                       "tier": names[tier.get(m.id, 1)]} for m in members],
        })
    return groups


def scan_dedupe(folders: list[str], progress=None) -> DedupeSession:
    roots: list[Path] = []
    for folder in folders:
        root = Path(folder or "")
        if not folder or not root.is_dir():
            raise SweepError(f"Folder not found: {folder}")
        if root.resolve() not in roots:
            roots.append(root.resolve())
    if not roots:
        raise SweepError("Add at least one folder.")
    paths = [p for root in roots for p in _media_in(root, IMAGE_EXTENSIONS)]
    items = []
    for n, path in enumerate(paths, start=1):
        items.append(describe_for_dedupe(n, path))
        if progress:
            progress("Looking at your photos", n, len(paths))
    if progress:
        progress("Comparing", len(paths), len(paths))
    session = DedupeSession(secrets.token_hex(8), roots, {it.id: it for it in items})
    session.groups = find_dupe_groups(items)
    return session


def confirm_group(session: DedupeSession, group_index: int, keep_id: str) -> dict:
    if not 0 <= group_index < len(session.groups):
        raise SweepError("That group doesn't exist.")
    group = session.groups[group_index]
    if group.get("done"):
        raise SweepError("That group is already done.")
    ids = [it["id"] for it in group["items"]]
    if keep_id not in ids:
        raise SweepError("Pick a photo from this group to keep.")
    moved = 0
    for item_id in ids:
        item = session.items[item_id]
        if item_id != keep_id and item.path.is_file():
            move_into(item.path, "delete")  # into delete/ inside that photo's own folder
            moved += 1
    group["done"], group["kept"] = True, keep_id
    return {"moved": moved}
