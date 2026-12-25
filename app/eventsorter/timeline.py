"""Turn the user's ordered groups and time slots into one timestamp and one file name per file.

Pure functions only: nothing here touches the disk.
"""
import math
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

MIN_GAP_SECONDS = 1
MIN_INDEX_WIDTH = 3


class TimelineError(ValueError):
    """The plan can't be made as asked; the message is shown to the user as-is."""


@dataclass(frozen=True)
class Slot:
    day: date
    start: time
    end: time

    def bounds(self, tz: ZoneInfo) -> tuple[datetime, datetime]:
        begin = datetime.combine(self.day, self.start, tzinfo=tz)
        finish = datetime.combine(self.day, self.end, tzinfo=tz)
        if finish < begin:  # e.g. 22:00 -> 01:00 runs past midnight
            finish += timedelta(days=1)
        return begin, finish


@dataclass(frozen=True)
class GroupPlan:
    name: str
    slot: Slot
    file_ids: tuple[str, ...]


@dataclass(frozen=True)
class Stamp:
    file_id: str
    group: str
    when: datetime  # timezone-aware local time
    position: int  # 1-based overall position in the event


def spread(count: int, begin: datetime, finish: datetime) -> list[datetime]:
    """Evenly spaced times from begin to finish inclusive, whole seconds, >= 1 s apart."""
    if count <= 0:
        return []
    if count == 1:
        return [begin]
    window = int((finish - begin).total_seconds())
    needed = (count - 1) * MIN_GAP_SECONDS
    if window < needed:
        raise TimelineError(
            f"{count} files need at least {_duration(needed)} between start and end, "
            f"but the slot is only {_duration(max(window, 0))}. Please make the time slot longer."
        )
    step = window / (count - 1)
    # floor(x + 0.5) rather than round(): round() is banker's rounding and could make two equal.
    return [begin + timedelta(seconds=math.floor(i * step + 0.5)) for i in range(count)]


def _duration(seconds: int) -> str:
    minutes, secs = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    parts = [f"{hours} h" if hours else "", f"{minutes} min" if minutes else "", f"{secs} s" if secs else ""]
    return " ".join(p for p in parts if p) or "0 s"


def plan_timeline(groups: list[GroupPlan], timezone: str) -> tuple[list[Stamp], list[str]]:
    """Return stamps in final order, plus friendly warnings (e.g. overlapping slots)."""
    tz = ZoneInfo(timezone)
    timed: list[tuple[datetime, int, int, str, str]] = []
    windows: list[tuple[datetime, datetime, str]] = []
    for order, group in enumerate(groups):
        if not group.file_ids:
            continue
        begin, finish = group.slot.bounds(tz)
        try:
            times = spread(len(group.file_ids), begin, finish)
        except TimelineError as err:
            raise TimelineError(f"{group.name}: {err}") from err
        windows.append((begin, finish, group.name))
        timed.extend((when, order, i, fid, group.name) for i, (when, fid) in enumerate(zip(times, group.file_ids)))
    timed.sort(key=lambda row: (row[0], row[1], row[2]))
    for (a, *_), (b, *_) in zip(timed, timed[1:]):
        if a == b:
            raise TimelineError(
                f"Two files would get the same time ({a:%d %b %H:%M:%S}). "
                "Please move the overlapping time slots apart."
            )
    stamps = [Stamp(fid, name, when, pos) for pos, (when, _, _, fid, name) in enumerate(timed, start=1)]
    return stamps, _overlap_warnings(windows)


def _overlap_warnings(windows: list[tuple[datetime, datetime, str]]) -> list[str]:
    ordered = sorted(windows, key=lambda w: (w[0], w[1]))
    return [
        f"“{a_name}” and “{b_name}” have overlapping time slots, so their photos will mix together in the gallery."
        for (_, a_end, a_name), (b_start, _, b_name) in zip(ordered, ordered[1:])
        if b_start < a_end
    ]


def slugify(name: str) -> str:
    """'Cafe Hangout @ KL!' -> 'cafe-hangout-kl'. Never empty."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    return slug[:40].strip("-") or "event"


def file_name(stamp: Stamp, slug: str, total: int, extension: str) -> str:
    width = max(MIN_INDEX_WIDTH, len(str(total)))
    when = stamp.when
    return f"{when:%Y%m%d}_{when:%H%M%S}_{slug}_{stamp.position:0{width}d}{extension.lower()}"


def offset_text(when: datetime) -> str:
    """'+08:00' style offset for EXIF OffsetTime fields."""
    raw = when.strftime("%z")  # '+0800'
    return f"{raw[:3]}:{raw[3:]}"


def default_slots(counts: list[int], day: date, start: time, end: time) -> list[Slot]:
    """Split one day's window into slots sized by how many files each group has.

    Each slot starts one second after the previous one ends: slot ends are inclusive,
    so sharing a boundary second would give two files the same time.
    """
    if not counts:
        return []
    begin = datetime.combine(day, start)
    finish = datetime.combine(day, end)
    if finish < begin:
        finish += timedelta(days=1)
    window = (finish - begin).total_seconds()
    total = sum(counts) or 1
    slots, cursor, done = [], begin, 0
    for i, count in enumerate(counts):
        done += count
        last = i == len(counts) - 1
        stop = finish if last else begin + timedelta(seconds=math.floor(window * done / total))
        slots.append(Slot(cursor.date(), cursor.time(), stop.time()))
        cursor = stop + timedelta(seconds=1)
    return slots
