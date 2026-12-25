from datetime import datetime, timedelta

import numpy as np
from PIL import Image

from eventsorter.features import basic_vector, dhash, hamming
from eventsorter.grouping import (
    NO_PREVIEW, ODDS_AND_ENDS, UNSURE_TIMES, Item, agglomerate, by_date, by_label, by_similarity,
    find_duplicates, load_settings,
)

T0 = datetime(2026, 12, 13, 14, 0)


def unit(*values):
    v = np.array(values, dtype=np.float32)
    return v / np.linalg.norm(v)


def item(n, minutes=0, weak=False, sha=None, pixels=100, dh=None):
    return Item(f"f{n:04d}", sha or f"{n:040d}", T0 + timedelta(minutes=minutes), weak, pixels, dh)


def test_agglomerate_finds_two_clear_clusters():
    vectors = np.stack([unit(1, 0.05, 0), unit(1, 0, 0.05), unit(0, 1, 0.02), unit(0.03, 1, 0)])
    clusters = sorted(sorted(c) for c in agglomerate(vectors, 0.9))
    assert clusters == [[0, 1], [2, 3]]


def test_agglomerate_empty_and_single():
    assert agglomerate(np.zeros((0, 3)), 0.5) == []
    assert agglomerate(np.stack([unit(1, 0, 0)]), 0.5) == [[0]]


def test_similarity_groups_are_in_time_order_and_numbered():
    items = [item(1, 60), item(2, 61), item(3, 0), item(4, 1)]
    vectors = {items[0].sha1: unit(1, 0, 0), items[1].sha1: unit(1, 0.02, 0),
               items[2].sha1: unit(0, 1, 0), items[3].sha1: unit(0.02, 1, 0)}
    drafts = by_similarity(items, vectors, use_ai=False)
    assert [d.name for d in drafts] == ["Moment 1", "Moment 2"]
    assert drafts[0].file_ids == ("f0003", "f0004")  # the earlier scene comes first


def test_similarity_puts_files_without_a_preview_last():
    items = [item(1), item(2, 1), item(3, 2)]
    vectors = {items[0].sha1: unit(1, 0, 0), items[1].sha1: unit(1, 0.01, 0)}
    drafts = by_similarity(items, vectors, use_ai=False)
    assert drafts[-1].name == NO_PREVIEW and drafts[-1].file_ids == ("f0003",)


def test_similarity_collects_far_away_singletons_into_odds_and_ends():
    items = [item(1), item(2, 1), item(3, 2)]
    vectors = {items[0].sha1: unit(1, 0, 0), items[1].sha1: unit(1, 0.01, 0), items[2].sha1: unit(0, 0, 1)}
    names = [d.name for d in by_similarity(items, vectors, use_ai=False)]
    assert names == ["Moment 1", ODDS_AND_ENDS]


def test_similarity_names_groups_from_labels_when_ai_is_available():
    labels = load_settings()["labels"]
    label_vectors = np.eye(len(labels), dtype=np.float32)
    items = [item(1), item(2, 1)]
    food = label_vectors[0]
    drafts = by_similarity(items, {items[0].sha1: food, items[1].sha1: food}, True, label_vectors)
    assert drafts[0].name == labels[0]["name"]


def test_label_sort_buckets_by_best_label_and_other():
    labels = load_settings()["labels"]
    n = len(labels)
    label_vectors = np.eye(n, dtype=np.float32)
    items = [item(1), item(2, 1), item(3, 2)]
    vectors = {
        items[0].sha1: label_vectors[0], items[1].sha1: label_vectors[4],
        items[2].sha1: unit(*([1.0] * n)),  # equally close to everything -> low confidence -> Other
    }
    names = {d.name: d.file_ids for d in by_label(items, vectors, label_vectors)}
    assert names[labels[0]["name"]] == ("f0001",)
    assert names[labels[4]["name"]] == ("f0002",)
    assert names["Other"] == ("f0003",)


def test_date_sort_splits_on_gaps_and_parks_weak_dates():
    items = [item(1, 0), item(2, 10), item(3, 90), item(4, 5, weak=True)]
    drafts = by_date(items)
    assert [d.file_ids for d in drafts] == [("f0001", "f0002"), ("f0003",), ("f0004",)]
    assert drafts[0].name == "From 2:00 pm" and drafts[-1].name == UNSURE_TIMES


def test_duplicates_exact_and_near_with_keeper_first():
    items = [item(1, sha="a" * 40, pixels=10), item(2, sha="a" * 40, pixels=50),
             item(3, dh=0b1111, pixels=5), item(4, dh=0b1110, pixels=9), item(5, dh=(1 << 64) - 1)]
    sets = sorted(find_duplicates(items, {}, use_ai=False))
    assert sets == [["f0002", "f0001"], ["f0004", "f0003"]]


def test_near_duplicates_need_high_ai_similarity_too():
    a, b = item(1, dh=0), item(2, dh=1)
    vectors = {a.sha1: unit(1, 0, 0), b.sha1: unit(0, 1, 0)}
    assert find_duplicates([a, b], vectors, use_ai=True) == []
    vectors[b.sha1] = unit(1, 0.01, 0)
    assert len(find_duplicates([a, b], vectors, use_ai=True)) == 1


def test_near_duplicates_without_ai_need_matching_colours_too():
    # dHash only sees brightness patterns: two different-coloured pictures with the same layout hash alike.
    a, b = item(1, dh=0), item(2, dh=0)
    vectors = {a.sha1: unit(1, 0, 0), b.sha1: unit(0, 1, 0)}
    assert find_duplicates([a, b], vectors, use_ai=False) == []
    vectors[b.sha1] = unit(1, 0.01, 0)
    assert len(find_duplicates([a, b], vectors, use_ai=False)) == 1


def test_dhash_is_stable_under_resize_and_differs_for_other_pictures():
    gradient = Image.linear_gradient("L").convert("RGB")
    rotated = gradient.transpose(Image.Transpose.ROTATE_90)
    assert hamming(dhash(gradient), dhash(gradient.resize((64, 64)))) <= 4
    assert hamming(dhash(gradient), dhash(rotated)) > 10


def test_basic_vector_is_unit_and_prefers_similar_pictures():
    red = Image.new("RGB", (100, 100), (220, 40, 40))
    red2 = Image.new("RGB", (120, 90), (210, 50, 45))
    blue = Image.new("RGB", (100, 100), (30, 60, 220))
    a, b, c = basic_vector(red), basic_vector(red2), basic_vector(blue)
    assert abs(np.linalg.norm(a) - 1) < 1e-5
    assert a @ b > a @ c
