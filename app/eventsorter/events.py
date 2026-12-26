"""One event from folder to output: scan, suggest groups, keep the board, preview, stamp.

State is one plain JSON file per event in `<data dir>/sessions/`. No database.
"""
import json
import os
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import clip as clip_model
from .config import DEFAULT_TIMEZONE, data_dir, thumbs_dir
from .dates import DateSource
from .features import fingerprint
from .grouping import (
    SORT_METHODS, Draft, Item, by_date, by_label, by_similarity, find_duplicates, label_text_vectors,
)
from .scanner import MediaFile, scan_folder
from .stamper import StampJob, output_folder_for, stamp_event
from .thumbs import make_thumbnail
from .timeline import GroupPlan, Slot, TimelineError, default_slots, file_name, plan_timeline, slugify

Progress = Callable[[str, int, int], None]
GROUP_COLORS = ("coral", "sage", "butter", "sky", "lilac", "peach")
ID_PATTERN = re.compile(r"^[a-z0-9-]{1,64}$")
GROUP_ID = re.compile(r"^g[a-z0-9]{1,16}$")
MAX_NAME = 80
EXAMPLE_NAMES = 5
WEAK_FORMATS = frozenset({".png", ".webp"})


class EventError(ValueError):
    """Bad input or state. The message is safe and friendly to show the user."""


def sessions_dir() -> Path:
    return data_dir() / "sessions"


def _session_path(event_id: str) -> Path:
    if not isinstance(event_id, str) or not ID_PATTERN.match(event_id):
        raise EventError("That event doesn't exist.")
    return sessions_dir() / f"{event_id}.json"


class BoardConflict(EventError):
    """The board was changed from another device after this one last looked."""


def revision_of(event: dict) -> int:
    """Goes up by one on every real board change, so a second device can tell it is out of date."""
    return int(event.get("revision", 0))


def save(event: dict) -> dict:
    path = _session_path(event["id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".json.part")
    partial.write_text(json.dumps(event, ensure_ascii=False, indent=1), encoding="utf-8")
    partial.replace(path)  # atomic: a crash never leaves half a file
    return event


def load(event_id: str) -> dict:
    path = _session_path(event_id)
    if not path.is_file():
        raise EventError("That event doesn't exist.")
    return json.loads(path.read_text(encoding="utf-8"))


def remove(event_id: str) -> None:
    """Forget an event: deletes only Dayroll's own saved progress, never photos or output folders."""
    if load(event_id).get("status") == "scanning":
        raise EventError("This event is still scanning. Wait for it to finish first.")
    _session_path(event_id).unlink(missing_ok=True)


def list_events() -> list[dict]:
    folder = sessions_dir()
    if not folder.is_dir():
        return []
    events = []
    for path in folder.glob("*.json"):
        try:
            e = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        summary = {k: e.get(k) for k in ("id", "name", "folder", "status", "created")}
        events.append(summary | {"files": len(e.get("files", []))})
    return sorted(events, key=lambda e: e.get("created") or "", reverse=True)


def parse_day(value) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as err:
        raise EventError("Please pick a valid date.") from err


def parse_time(value) -> time:
    try:
        return time.fromisoformat(value)
    except (TypeError, ValueError) as err:
        raise EventError("Please pick a valid time.") from err


def check_timezone(name) -> str:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, TypeError) as err:
        raise EventError("That timezone isn't recognised.") from err
    return name


def new_event(folder: str, name: str, sort_method: str, day: str, start: str, end: str,
              timezone: str = DEFAULT_TIMEZONE, recursive: bool = False) -> dict:
    root = Path(folder or "")
    if not folder or not root.is_dir():
        raise EventError("That folder doesn't exist.")
    if sort_method not in SORT_METHODS:
        raise EventError("Please choose how to sort.")
    if sort_method == "label" and not clip_model.is_installed():
        raise EventError("Sorting by content needs the AI model. Download it first, or pick another way.")
    clean = (name or "").strip()[:MAX_NAME] or root.name
    parse_day(day), parse_time(start), parse_time(end)
    slug = slugify(clean)
    return {
        "id": f"{slug}-{secrets.token_hex(3)}", "name": clean, "slug": slug,
        "folder": str(root.resolve()), "recursive": bool(recursive), "sort_method": sort_method,
        "timezone": check_timezone(timezone), "day": {"date": day, "start": start, "end": end},
        "created": datetime.now().isoformat(timespec="seconds"), "status": "scanning",
        "files": [], "groups": [], "left_out": [], "duplicates": [], "ai": False, "result": None,
    }


def _file_record(index: int, media: MediaFile, thumb: Path | None) -> dict:
    return {
        "id": f"f{index:04d}", "path": str(media.path), "name": media.name, "kind": media.kind,
        "size": media.size, "sha1": media.sha1, "width": media.width, "height": media.height,
        "mtime": media.mtime.timestamp(), "best_date": media.best_date.isoformat(),
        "date_source": media.date_source.value, "weak": media.date_source.is_weak, "thumb": thumb is not None,
    }


def to_media(record: dict) -> MediaFile:
    return MediaFile(
        path=Path(record["path"]), name=record["name"], kind=record["kind"], size=record["size"],
        sha1=record["sha1"], width=record["width"], height=record["height"],
        mtime=datetime.fromtimestamp(record["mtime"]), exif_date=None, name_date=None,
        best_date=datetime.fromisoformat(record["best_date"]), date_source=DateSource(record["date_source"]),
    )


def _thumbnails(files: list[MediaFile], ffmpeg: str | None, progress: Progress) -> list[Path | None]:
    cache = thumbs_dir()
    results: list[Path | None] = [None] * len(files)
    with ThreadPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) - 1)) as pool:
        futures = {pool.submit(make_thumbnail, f, cache, ffmpeg): i for i, f in enumerate(files)}
        for done, future in enumerate(futures, start=1):
            results[futures[future]] = future.result()
            progress("Making previews", done, len(files))
    return results


def _vectors(method: str, items: list[Item], thumbs: dict[str, Path], progress: Progress):
    """(vectors by sha1, label vectors or None, used_ai)."""
    if method == "date":
        return {}, None, False
    if clip_model.is_installed():
        progress("Waking up the AI", 0, 1)
        model = clip_model.Clip()
        unique = [(sha1, thumbs[sha1]) for sha1 in dict.fromkeys(it.sha1 for it in items) if sha1 in thumbs]
        vectors = clip_model.cached_image_embeddings(
            model, unique, lambda d, t: progress("Looking at your photos", d, t))
        return vectors, label_text_vectors(model), True
    vectors = {}
    for n, (sha1, thumb) in enumerate(thumbs.items(), start=1):
        vectors[sha1] = fingerprint(thumb)[1]
        progress("Comparing photos", n, len(thumbs))
    return vectors, None, False


def _drafts(method: str, items: list[Item], vectors: dict, label_vectors, use_ai: bool) -> list[Draft]:
    if method == "date":
        return by_date(items)
    if method == "label":
        return by_label(items, vectors, label_vectors)
    return by_similarity(items, vectors, use_ai, label_vectors)


def run_scan(event: dict, exiftool: str, ffmpeg: str | None, progress: Progress | None = None) -> dict:
    report = progress or (lambda *_: None)
    report("Reading your files", 0, 1)
    media = scan_folder(Path(event["folder"]), exiftool, event["recursive"],
                        lambda d, t: report("Reading your files", d, t))
    if not media:
        raise EventError("No photos or videos were found in that folder.")
    thumbs = _thumbnails(media, ffmpeg, report)
    files = [_file_record(i, m, t) for i, (m, t) in enumerate(zip(media, thumbs), start=1)]
    thumb_by_sha = {m.sha1: t for m, t in zip(media, thumbs) if t is not None}
    hashes = {sha1: fingerprint(t)[0] for sha1, t in thumb_by_sha.items()}
    items = [Item(f["id"], f["sha1"], m.best_date, f["weak"], (m.width or 0) * (m.height or 0),
                  hashes.get(f["sha1"])) for f, m in zip(files, media)]
    vectors, label_vectors, use_ai = _vectors(event["sort_method"], items, thumb_by_sha, report)
    drafts = _drafts(event["sort_method"], items, vectors, label_vectors, use_ai)
    report("Sniffing out duplicates", 0, 1)
    duplicates = find_duplicates(items, vectors, use_ai)
    day = event["day"]
    slots = default_slots([len(d.file_ids) for d in drafts], parse_day(day["date"]),
                          parse_time(day["start"]), parse_time(day["end"]))
    groups = [
        {"id": f"g{n}", "name": d.name, "icon": d.icon, "color": GROUP_COLORS[(n - 1) % len(GROUP_COLORS)],
         "file_ids": list(d.file_ids), "slot": slot_json(slot)}
        for n, (d, slot) in enumerate(zip(drafts, slots), start=1)
    ]
    return save(event | {"files": files, "groups": groups, "duplicates": duplicates,
                         "ai": use_ai, "status": "review"})


def slot_json(slot: Slot) -> dict:
    return {"date": slot.day.isoformat(), "start": slot.start.strftime("%H:%M:%S"),
            "end": slot.end.strftime("%H:%M:%S")}


def _clean_group(raw: dict, known: set[str], seen: set[str]) -> dict:
    gid = str(raw.get("id", ""))
    if not GROUP_ID.match(gid):
        raise EventError("A group on the board is broken. Please reload.")
    ids = [str(i) for i in raw.get("file_ids", [])]
    if any(i not in known or i in seen for i in ids) or len(set(ids)) != len(ids):
        raise EventError("A photo is on the board twice or doesn't belong to this event. Please reload.")
    slot = raw.get("slot") or {}
    parse_day(slot.get("date")), parse_time(slot.get("start")), parse_time(slot.get("end"))
    color = raw.get("color")
    return {
        "id": gid, "name": (str(raw.get("name", "")).strip() or "Untitled")[:MAX_NAME],
        "icon": str(raw.get("icon", "spark"))[:16],
        "color": color if color in GROUP_COLORS else GROUP_COLORS[0],
        "file_ids": ids, "slot": {k: str(slot[k]) for k in ("date", "start", "end")},
    }


def apply_board(event: dict, board: dict) -> dict:
    """Validate a full board from the browser and save it. Every file must appear exactly once."""
    if event.get("status") != "review":
        raise EventError("This event can't be changed any more.")
    seen_revision = board.get("revision")
    if seen_revision is not None and seen_revision != revision_of(event):
        raise BoardConflict("This event was changed on another device. Showing the latest version.")
    known = {f["id"] for f in event["files"]}
    groups, seen = [], set()
    for raw in board.get("groups", []):
        group = _clean_group(raw, known, seen)
        if any(g["id"] == group["id"] for g in groups):
            raise EventError("A group on the board is broken. Please reload.")
        seen.update(group["file_ids"])
        groups.append(group)
    if seen != known:
        raise EventError("Some photos went missing from the board. Please reload.")
    left_out = sorted({str(i) for i in board.get("left_out", [])} & known)
    timezone = check_timezone(board.get("timezone", event["timezone"]))
    unchanged = (groups == event.get("groups") and left_out == event.get("left_out")
                 and timezone == event.get("timezone"))
    if unchanged:
        return event
    return save(event | {"groups": groups, "left_out": left_out, "timezone": timezone,
                         "revision": revision_of(event) + 1})


def plan(event: dict) -> tuple[list[StampJob], list[str]]:
    by_id = {f["id"]: f for f in event["files"]}
    left_out = set(event["left_out"])
    group_plans = [
        GroupPlan(g["name"], Slot(parse_day(g["slot"]["date"]), parse_time(g["slot"]["start"]),
                                  parse_time(g["slot"]["end"])),
                  tuple(i for i in g["file_ids"] if i not in left_out))
        for g in event["groups"]
    ]
    stamps, warnings = plan_timeline(group_plans, event["timezone"])
    jobs = [StampJob(to_media(by_id[s.file_id]), s,
                     file_name(s, event["slug"], len(stamps), Path(by_id[s.file_id]["name"]).suffix))
            for s in stamps]
    weak_formats = sum(1 for j in jobs if j.source.path.suffix.lower() in WEAK_FORMATS)
    if weak_formats:
        warnings.append(f"{weak_formats} PNG/WebP file(s): some galleries ignore dates inside these "
                        "formats, so the file date is set as well.")
    return jobs, warnings


def preview(event: dict) -> dict:
    try:
        jobs, warnings = plan(event)
    except TimelineError as err:
        return {"ok": False, "error": str(err)}
    if not jobs:
        return {"ok": False, "error": "Every photo is left out, so there's nothing to write."}
    days: dict[str, dict] = {}
    for job in jobs:
        key = job.stamp.when.date().isoformat()
        entry = days.setdefault(key, {"date": key, "first": job.stamp.when.isoformat(), "count": 0})
        entry["last"], entry["count"] = job.stamp.when.isoformat(), entry["count"] + 1
    return {
        "ok": True, "photos": sum(1 for j in jobs if j.source.kind == "photo"),
        "videos": sum(1 for j in jobs if j.source.kind == "video"), "left_out": len(event["left_out"]),
        "days": list(days.values()), "timezone": event["timezone"],
        "warnings": warnings, "output": str(output_folder_for(Path(event["folder"]))),
        "examples": [j.new_name for j in jobs[:EXAMPLE_NAMES]],
        "order": [{"id": j.stamp.file_id, "when": j.stamp.when.isoformat(), "name": j.new_name} for j in jobs],
    }


def stamp(event: dict, exiftool: str, progress: Progress | None = None) -> dict:
    if event.get("status") != "review":
        raise EventError("This event was already written.")
    jobs, warnings = plan(event)
    output = output_folder_for(Path(event["folder"]))
    report = stamp_event(jobs, Path(event["folder"]), output, exiftool, progress)
    result = {
        "output": str(report.output_dir), "staging": str(report.staging_dir) if report.staging_dir else None,
        "photos": report.photos, "videos": report.videos, "left_out": len(event["left_out"]),
        "file_time_only": list(report.file_time_only), "warnings": warnings,
        "finished": datetime.now().isoformat(timespec="seconds"),
    }
    return save(event | {"status": "stamped", "result": result})
