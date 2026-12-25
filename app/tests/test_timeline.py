from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from eventsorter.timeline import (
    GroupPlan, Slot, Stamp, TimelineError, default_slots, file_name, offset_text,
    plan_timeline, slugify, spread,
)

KL = ZoneInfo("Asia/Kuala_Lumpur")
DAY = date(2026, 12, 13)


def at(h, m, s=0, day=DAY):
    return datetime.combine(day, time(h, m, s), tzinfo=KL)


def test_one_photo_gets_the_start_time():
    assert spread(1, at(14, 0), at(15, 0)) == [at(14, 0)]


def test_two_photos_get_start_and_end():
    assert spread(2, at(14, 0), at(15, 0)) == [at(14, 0), at(15, 0)]


def test_spread_is_even_and_inclusive():
    assert spread(5, at(14, 0), at(14, 1)) == [at(14, 0, s) for s in (0, 15, 30, 45)] + [at(14, 1)]


def test_spread_is_at_least_one_second_apart_with_awkward_steps():
    times = spread(8, at(14, 0), at(14, 0, 9))
    gaps = [(b - a).total_seconds() for a, b in zip(times, times[1:])]
    assert min(gaps) >= 1 and times[-1] == at(14, 0, 9)


def test_window_exactly_long_enough_is_fine():
    assert len(spread(61, at(14, 0), at(14, 1))) == 61


def test_window_too_short_is_refused_not_overlapped():
    with pytest.raises(TimelineError, match="make the time slot longer"):
        spread(62, at(14, 0), at(14, 1))


def test_zero_files_gives_nothing():
    assert spread(0, at(14, 0), at(15, 0)) == []


def test_slot_past_midnight_ends_next_day():
    begin, finish = Slot(DAY, time(22, 0), time(1, 0)).bounds(KL)
    assert begin == at(22, 0) and finish == at(1, 0, day=date(2026, 12, 14))


def test_plan_orders_groups_by_their_slot_times():
    lunch = GroupPlan("Lunch", Slot(DAY, time(12, 0), time(13, 0)), ("c", "d"))
    morning = GroupPlan("Arrival", Slot(DAY, time(10, 0), time(10, 30)), ("a", "b"))
    stamps, warnings = plan_timeline([lunch, morning], "Asia/Kuala_Lumpur")
    assert [s.file_id for s in stamps] == ["a", "b", "c", "d"]
    assert [s.position for s in stamps] == [1, 2, 3, 4]
    assert stamps[0].when == at(10, 0) and stamps[-1].when == at(13, 0)
    assert warnings == []


def test_plan_multi_day_event():
    sat = GroupPlan("Beach", Slot(DAY, time(9, 0), time(17, 0)), ("a", "b"))
    sun = GroupPlan("Breakfast", Slot(date(2026, 12, 14), time(8, 0), time(9, 0)), ("c",))
    stamps, _ = plan_timeline([sun, sat], "Asia/Kuala_Lumpur")
    assert [s.file_id for s in stamps] == ["a", "b", "c"]
    assert stamps[2].when.date() == date(2026, 12, 14)


def test_plan_warns_about_overlapping_slots():
    a = GroupPlan("Cafe", Slot(DAY, time(14, 0), time(15, 0)), ("a", "b"))
    b = GroupPlan("Mall", Slot(DAY, time(14, 30), time(16, 0)), ("c", "d"))
    _, warnings = plan_timeline([a, b], "Asia/Kuala_Lumpur")
    assert len(warnings) == 1 and "Cafe" in warnings[0] and "Mall" in warnings[0]


def test_plan_refuses_two_files_at_the_same_second():
    a = GroupPlan("A", Slot(DAY, time(14, 0), time(15, 0)), ("a",))
    b = GroupPlan("B", Slot(DAY, time(14, 0), time(15, 0)), ("b",))
    with pytest.raises(TimelineError, match="same time"):
        plan_timeline([a, b], "Asia/Kuala_Lumpur")


def test_plan_names_the_group_whose_slot_is_too_short():
    a = GroupPlan("Selfies", Slot(DAY, time(14, 0), time(14, 0, 1)), ("a", "b", "c"))
    with pytest.raises(TimelineError, match="Selfies"):
        plan_timeline([a], "Asia/Kuala_Lumpur")


def test_plan_skips_empty_groups():
    a = GroupPlan("Empty", Slot(DAY, time(14, 0), time(14, 0)), ())
    stamps, _ = plan_timeline([a], "Asia/Kuala_Lumpur")
    assert stamps == []


@pytest.mark.parametrize("name, slug", [
    ("Cafe Hangout @ KL!", "cafe-hangout-kl"),
    ("  Raya  2026 ", "raya-2026"),
    ("Café crème", "cafe-creme"),
    ("!!!", "event"),
])
def test_slugify(name, slug):
    assert slugify(name) == slug


def test_file_name_sorts_like_time():
    stamp = Stamp("a", "Food", at(14, 30, 5), 7)
    assert file_name(stamp, "cafe-hangout", 120, ".JPG") == "20261213_143005_cafe-hangout_007.jpg"


def test_file_name_pads_to_total():
    stamp = Stamp("a", "Food", at(9, 0), 42)
    assert file_name(stamp, "trip", 1500, ".mp4") == "20261213_090000_trip_0042.mp4"


def test_offset_text():
    assert offset_text(at(14, 0)) == "+08:00"
    assert offset_text(datetime(2026, 7, 1, 12, tzinfo=ZoneInfo("America/New_York"))) == "-04:00"


def test_default_slots_split_by_count_one_second_apart():
    slots = default_slots([1, 3], DAY, time(14, 0), time(18, 0))
    assert slots == [Slot(DAY, time(14, 0), time(15, 0)), Slot(DAY, time(15, 0, 1), time(18, 0))]


def test_default_slots_never_give_two_files_the_same_second():
    counts = [4, 4, 4]
    slots = default_slots(counts, DAY, time(10, 0), time(18, 0))
    groups = [GroupPlan(f"G{i}", slot, tuple(f"{i}-{k}" for k in range(n)))
              for i, (slot, n) in enumerate(zip(slots, counts))]
    stamps, warnings = plan_timeline(groups, "Asia/Kuala_Lumpur")
    assert len({s.when for s in stamps}) == 12
    assert warnings == []


def test_default_slots_empty():
    assert default_slots([], DAY, time(14, 0), time(18, 0)) == []
