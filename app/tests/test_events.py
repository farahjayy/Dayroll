"""End-to-end Event Sorter pipeline on synthetic photos (basic look-alike mode, no AI model)."""
from pathlib import Path

import pytest
from PIL import Image

from eventsorter import clip as clip_model
from eventsorter import events
from eventsorter.scanner import sha1_of


def scene(path: Path, tint: tuple[int, int, int], rotate: bool, shift: int) -> None:
    grad = Image.linear_gradient("L").resize((320, 240))
    if rotate:
        grad = grad.transpose(Image.Transpose.ROTATE_90).resize((320, 240))
    bands = [grad.point(lambda v, t=t: min(255, v * t // 255 + shift)) for t in tint]
    Image.merge("RGB", bands).save(path, "JPEG", quality=90)


@pytest.fixture(autouse=True)
def no_ai(monkeypatch):
    monkeypatch.setattr(clip_model, "is_installed", lambda folder=None: False)


@pytest.fixture
def two_scenes(tmp_path):
    folder = tmp_path / "Hangout"
    folder.mkdir()
    for n in range(3):
        scene(folder / f"IMG_20261213_1400{n:02d}.jpg", (255, 120, 90), False, n * 4)
        scene(folder / f"IMG_20261213_1600{n:02d}.jpg", (80, 140, 255), True, n * 4)
    return folder


def make_event(folder, **overrides):
    args = dict(folder=str(folder), name="Hangout", sort_method="similarity",
                day="2026-12-13", start="14:00", end="18:00") | overrides
    return events.save(events.new_event(**args))


def board_of(event):
    return {"groups": [dict(g) for g in event["groups"]], "left_out": list(event["left_out"]),
            "timezone": event["timezone"]}


def test_new_event_validates_input(tmp_path):
    with pytest.raises(events.EventError, match="folder"):
        events.new_event(str(tmp_path / "missing"), "x", "similarity", "2026-12-13", "14:00", "15:00")
    with pytest.raises(events.EventError, match="sort"):
        events.new_event(str(tmp_path), "x", "magic", "2026-12-13", "14:00", "15:00")
    with pytest.raises(events.EventError, match="AI model"):
        events.new_event(str(tmp_path), "x", "label", "2026-12-13", "14:00", "15:00")
    with pytest.raises(events.EventError, match="date"):
        events.new_event(str(tmp_path), "x", "date", "13/12/2026", "14:00", "15:00")
    with pytest.raises(events.EventError, match="timezone"):
        events.new_event(str(tmp_path), "x", "date", "2026-12-13", "14:00", "15:00", timezone="Mars/Base")


def test_scan_groups_two_scenes_and_saves_a_session(two_scenes, exiftool, ffmpeg):
    event = events.run_scan(make_event(two_scenes), exiftool, ffmpeg)
    assert event["status"] == "review" and len(event["files"]) == 6
    names = {f["id"]: f["name"] for f in event["files"]}
    groups = [sorted(names[i][13:15] for i in g["file_ids"]) for g in event["groups"]]
    assert groups == [["14", "14", "14"], ["16", "16", "16"]]  # each scene together, earlier one first
    assert event["groups"][0]["slot"]["start"] == "14:00:00"
    assert event["groups"][-1]["slot"]["end"] == "18:00:00"
    assert events.load(event["id"]) == event
    assert any(e["id"] == event["id"] for e in events.list_events())


def test_scan_of_empty_folder_is_a_friendly_error(tmp_path, exiftool):
    with pytest.raises(events.EventError, match="No photos"):
        events.run_scan(make_event(tmp_path), exiftool, None)


def test_date_sort_groups_by_existing_times(two_scenes, exiftool, ffmpeg):
    event = events.run_scan(make_event(two_scenes, sort_method="date"), exiftool, ffmpeg)
    assert [g["name"] for g in event["groups"]] == ["From 2:00 pm", "From 4:00 pm"]


def test_board_rejects_lost_duplicated_or_foreign_photos(two_scenes, exiftool, ffmpeg):
    event = events.run_scan(make_event(two_scenes), exiftool, ffmpeg)
    lost = board_of(event)
    lost["groups"][0]["file_ids"] = lost["groups"][0]["file_ids"][1:]
    with pytest.raises(events.EventError, match="missing"):
        events.apply_board(event, lost)
    twice = board_of(event)
    twice["groups"][1]["file_ids"] = twice["groups"][1]["file_ids"] + [twice["groups"][0]["file_ids"][0]]
    with pytest.raises(events.EventError, match="twice"):
        events.apply_board(event, twice)
    foreign = board_of(event)
    foreign["groups"][0]["file_ids"] = ["../../etc"]
    with pytest.raises(events.EventError):
        events.apply_board(event, foreign)
    bad_id = board_of(event)
    bad_id["groups"][0]["id"] = "<script>"
    with pytest.raises(events.EventError, match="broken"):
        events.apply_board(event, bad_id)


def test_board_revision_counts_real_changes_only(two_scenes, exiftool, ffmpeg):
    event = events.run_scan(make_event(two_scenes), exiftool, ffmpeg)
    start = events.revision_of(event)
    same = events.apply_board(event, board_of(event))
    assert events.revision_of(same) == start  # opening the board must not look like an edit
    edited = board_of(same)
    edited["groups"][0]["name"] = "Renamed"
    assert events.revision_of(events.apply_board(same, edited)) == start + 1


def test_board_saved_from_an_old_revision_is_refused(two_scenes, exiftool, ffmpeg):
    event = events.run_scan(make_event(two_scenes), exiftool, ffmpeg)
    seen = events.revision_of(event)
    other_device = board_of(event)
    other_device["groups"][0]["name"] = "From the phone"
    events.apply_board(event, other_device | {"revision": seen})
    stale = board_of(event)
    stale["groups"][0]["name"] = "From the laptop"
    with pytest.raises(events.BoardConflict):
        events.apply_board(events.load(event["id"]), stale | {"revision": seen})
    assert events.load(event["id"])["groups"][0]["name"] == "From the phone"


def test_preview_reports_too_short_slots_instead_of_overlapping(two_scenes, exiftool, ffmpeg):
    event = events.run_scan(make_event(two_scenes), exiftool, ffmpeg)
    board = board_of(event)
    board["groups"][0]["slot"] = {"date": "2026-12-13", "start": "14:00:00", "end": "14:00:01"}
    result = events.preview(events.apply_board(event, board))
    assert not result["ok"] and "longer" in result["error"]


def test_full_run_keeps_left_out_photos_in_place(two_scenes, exiftool, ffmpeg):
    before = {p.name: sha1_of(p) for p in two_scenes.iterdir()}
    event = events.run_scan(make_event(two_scenes), exiftool, ffmpeg)
    board = board_of(event)
    # The user drags one photo into the other group, swaps the time slots, and leaves one out.
    first, second = board["groups"]
    moved = first["file_ids"][0]
    first["file_ids"] = first["file_ids"][1:]
    first["slot"] = {"date": "2026-12-13", "start": "17:00:00", "end": "18:00:00"}
    second["file_ids"] = [moved] + second["file_ids"]
    second["slot"] = {"date": "2026-12-13", "start": "14:00:00", "end": "15:00:00"}
    board["left_out"] = [second["file_ids"][-1]]
    event = events.apply_board(event, board)

    preview = events.preview(event)
    assert preview["ok"] and preview["photos"] == 5 and preview["left_out"] == 1
    assert preview["order"][0]["id"] == moved  # the dragged photo now opens the day
    assert preview["examples"][0].startswith("20261213_140000_hangout_001")

    done = events.stamp(event, exiftool)
    result = done["result"]
    out = Path(result["output"])
    assert out.name == "Hangout - Dayroll" and result["photos"] == 5
    assert sorted(p.name for p in out.iterdir())[0].startswith("20261213_140000_hangout_001")
    staged = {p.name: sha1_of(p) for p in (two_scenes / "originals-replaced").iterdir()}
    left_in_place = {p.name: sha1_of(p) for p in two_scenes.iterdir() if p.is_file()}
    assert len(staged) == 5 and len(left_in_place) == 1
    assert staged | left_in_place == before  # nothing lost, nothing changed
    with pytest.raises(events.EventError):
        events.stamp(done, exiftool)  # can't write the same event twice


def test_unknown_or_malicious_event_ids_are_refused():
    for bad in ("../secrets", "nope", "A" * 100, "x/../../y"):
        with pytest.raises(events.EventError):
            events.load(bad)


def test_removing_an_event_forgets_it_but_never_touches_photos(two_scenes, exiftool, ffmpeg):
    event = events.run_scan(make_event(two_scenes), exiftool, ffmpeg)
    before = sorted(p.name for p in two_scenes.iterdir())
    events.remove(event["id"])
    assert event["id"] not in [e["id"] for e in events.list_events()]
    assert sorted(p.name for p in two_scenes.iterdir()) == before
    with pytest.raises(events.EventError):
        events.remove(event["id"])


def test_an_event_that_is_still_scanning_cannot_be_removed(tmp_path):
    event = events.save(make_event(tmp_path))
    with pytest.raises(events.EventError, match="scanning"):
        events.remove(event["id"])
