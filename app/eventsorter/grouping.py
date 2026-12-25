"""Suggest groups for the review board. The AI only suggests; the user has the final say.

Three ways to sort (chosen on the picker card):
- "similarity": photos that look alike (same place, same moment) go together. Default.
- "label": by content: food, selfies, scenery... (needs the AI model)
- "date": by the dates already in the files, split where there's a long gap.
"""
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

from .features import hamming

SETTINGS_FILE = Path(__file__).with_name("grouping.json")
SORT_METHODS = ("similarity", "label", "date")
NO_PREVIEW = "No preview"
ODDS_AND_ENDS = "Odds & ends"
UNSURE_TIMES = "Unsure times"
_LAST = frozenset({NO_PREVIEW, ODDS_AND_ENDS, UNSURE_TIMES})


@dataclass(frozen=True)
class Item:
    id: str
    sha1: str
    best_date: datetime
    weak_date: bool
    pixels: int = 0
    dhash: int | None = None


@dataclass(frozen=True)
class Draft:
    name: str
    icon: str
    file_ids: tuple[str, ...]


@lru_cache(maxsize=1)
def load_settings() -> dict:
    return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))


def agglomerate(vectors: np.ndarray, threshold: float) -> list[list[int]]:
    """Average-linkage clustering on cosine similarity of unit vectors; stops below threshold."""
    n = len(vectors)
    if n == 0:
        return []
    sim = (vectors @ vectors.T).astype(np.float64)
    np.fill_diagonal(sim, -np.inf)
    sizes = np.ones(n)
    members: list[list[int]] = [[i] for i in range(n)]
    while n > 1:
        i, j = divmod(int(np.argmax(sim)), n)
        if sim[i, j] < threshold:
            break
        merged = (sim[i] * sizes[i] + sim[j] * sizes[j]) / (sizes[i] + sizes[j])
        sim[i, :], sim[:, i] = merged, merged
        sim[j, :], sim[:, j] = -np.inf, -np.inf
        sim[i, i] = -np.inf
        sizes[i] += sizes[j]
        members[i] += members[j]
        members[j] = []
    return [m for m in members if m]


def _attach_singletons(
    clusters: list[list[int]], vectors: np.ndarray, floor: float
) -> tuple[list[list[int]], list[int]]:
    """Fold lone photos into the closest bigger group when close enough. Returns (groups, leftovers)."""
    big = [list(c) for c in clusters if len(c) > 1]
    lonely = [c[0] for c in clusters if len(c) == 1]
    if not big:
        return [list(c) for c in clusters], []
    centroids = np.stack([vectors[c].mean(axis=0) for c in big])
    centroids /= np.linalg.norm(centroids, axis=1, keepdims=True)
    leftovers = []
    for i in lonely:
        scores = centroids @ vectors[i]
        best = int(np.argmax(scores))
        if scores[best] >= floor:
            big[best].append(i)
        else:
            leftovers.append(i)
    return big, leftovers


def _ordered(items: list[Item], ids) -> list[str]:
    by_id = {it.id: it for it in items}
    return sorted(ids, key=lambda i: (by_id[i].best_date, i))


def _when(items_by_id: dict[str, Item], ids: tuple[str, ...]) -> datetime:
    strong = sorted(items_by_id[i].best_date for i in ids if not items_by_id[i].weak_date)
    pool = strong or sorted(items_by_id[i].best_date for i in ids)
    return pool[len(pool) // 2]


def order_drafts(items: list[Item], drafts: list[Draft]) -> list[Draft]:
    """Groups in rough time order (median reliable date); leftover buckets go last."""
    by_id = {it.id: it for it in items}
    drafts = [d for d in drafts if d.file_ids]
    return sorted(drafts, key=lambda d: (d.name in _LAST, _when(by_id, d.file_ids)))


def _unique_names(drafts: list[Draft]) -> list[Draft]:
    seen: dict[str, int] = {}
    result = []
    for d in drafts:
        seen[d.name] = seen.get(d.name, 0) + 1
        name = d.name if seen[d.name] == 1 else f"{d.name} {seen[d.name]}"
        result.append(Draft(name, d.icon, d.file_ids))
    return result


def _label_scores(vectors: np.ndarray, label_vectors: np.ndarray) -> np.ndarray:
    logits = 100.0 * vectors @ label_vectors.T
    logits -= logits.max(axis=1, keepdims=True)
    probs = np.exp(logits)
    return probs / probs.sum(axis=1, keepdims=True)


def _name_cluster(matrix: np.ndarray, cluster: list[int], label_vectors: np.ndarray | None) -> tuple[str, str]:
    if label_vectors is None:
        return "Moment", "spark"
    centroid = matrix[cluster].mean(axis=0, keepdims=True)
    centroid /= np.linalg.norm(centroid)
    label = load_settings()["labels"][int(np.argmax(_label_scores(centroid, label_vectors)[0]))]
    return label["name"], label["icon"]


def by_similarity(
    items: list[Item], vectors: dict[str, np.ndarray], use_ai: bool,
    label_vectors: np.ndarray | None = None,
) -> list[Draft]:
    cfg = load_settings()
    with_vec = [it for it in items if it.sha1 in vectors]
    drafts = []
    if with_vec:
        matrix = np.stack([vectors[it.sha1] for it in with_vec])
        threshold = cfg["similarity_threshold_ai" if use_ai else "similarity_threshold_basic"]
        clusters, leftovers = _attach_singletons(agglomerate(matrix, threshold), matrix,
                                                 threshold - cfg["attach_singletons_margin"])
        for cluster in clusters:
            name, icon = _name_cluster(matrix, cluster, label_vectors)
            drafts.append(Draft(name, icon, tuple(_ordered(items, [with_vec[i].id for i in cluster]))))
        if leftovers:
            drafts.append(Draft(ODDS_AND_ENDS, "spark", tuple(_ordered(items, [with_vec[i].id for i in leftovers]))))
    drafts += _no_preview(items, vectors)
    return _number_moments(_unique_names(order_drafts(items, drafts)))


def _number_moments(drafts: list[Draft]) -> list[Draft]:
    """After time-ordering, 'Moment' groups read 1, 2, 3... from the start of the day."""
    n, result = 0, []
    for d in drafts:
        if d.name == "Moment" or d.name.startswith("Moment "):
            n += 1
            d = Draft(f"Moment {n}", d.icon, d.file_ids)
        result.append(d)
    return result


def by_label(items: list[Item], vectors: dict[str, np.ndarray], label_vectors: np.ndarray) -> list[Draft]:
    cfg = load_settings()
    with_vec = [it for it in items if it.sha1 in vectors]
    drafts = []
    if with_vec:
        matrix = np.stack([vectors[it.sha1] for it in with_vec])
        probs = _label_scores(matrix, label_vectors)
        best = probs.argmax(axis=1)
        buckets: dict[int, list[int]] = {}
        for row, label in enumerate(best):
            key = int(label) if probs[row, label] >= cfg["label_min_confidence"] else -1
            buckets.setdefault(key, []).append(row)
        for label, rows in buckets.items():
            spec = cfg["labels"][label] if label >= 0 else {"name": cfg["other_label"], "icon": "spark"}
            sub = agglomerate(matrix[rows], cfg["label_split_threshold_ai"])
            if len(sub) > 1:
                sub, _ = _attach_singletons(sub, matrix[rows], -2.0)  # every lone photo joins a sub-group
            for cluster in sub:
                ids = [with_vec[rows[i]].id for i in cluster]
                drafts.append(Draft(spec["name"], spec["icon"], tuple(_ordered(items, ids))))
    drafts += _no_preview(items, vectors)
    return _unique_names(order_drafts(items, drafts))


def by_date(items: list[Item]) -> list[Draft]:
    gap = timedelta(minutes=load_settings()["date_gap_minutes"])
    strong = sorted((it for it in items if not it.weak_date), key=lambda it: (it.best_date, it.id))
    runs: list[list[Item]] = []
    for it in strong:
        if runs and it.best_date - runs[-1][-1].best_date <= gap:
            runs[-1].append(it)
        else:
            runs.append([it])
    drafts = [Draft(_clock(run[0].best_date), "clock", tuple(i.id for i in run)) for run in runs]
    weak = [it.id for it in items if it.weak_date]
    if weak:
        drafts.append(Draft(UNSURE_TIMES, "question", tuple(_ordered(items, weak))))
    return _unique_names(drafts)


def _clock(when: datetime) -> str:
    hour = when.hour % 12 or 12
    return f"From {hour}:{when.minute:02d} {'am' if when.hour < 12 else 'pm'}"


def _no_preview(items: list[Item], vectors: dict[str, np.ndarray]) -> list[Draft]:
    missing = [it.id for it in items if it.sha1 not in vectors]
    return [Draft(NO_PREVIEW, "question", tuple(_ordered(items, missing)))] if missing else []


def find_duplicates(items: list[Item], vectors: dict[str, np.ndarray], use_ai: bool) -> list[list[str]]:
    """Sets of exact (same SHA-1) and near duplicates. Suggested keeper (most pixels) comes first."""
    cfg = load_settings()
    parent = {it.id: it.id for it in items}

    def root(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def join(a: str, b: str) -> None:
        parent[root(a)] = root(b)

    first_by_sha: dict[str, str] = {}
    for it in items:
        if it.sha1 in first_by_sha:
            join(it.id, first_by_sha[it.sha1])
        else:
            first_by_sha[it.sha1] = it.id
    limit = cfg["near_duplicate_dhash_max" if use_ai else "near_duplicate_dhash_max_without_ai"]
    hashed = [it for it in items if it.dhash is not None]
    for a_index, a in enumerate(hashed):
        for b in hashed[a_index + 1:]:
            if a.sha1 == b.sha1 or hamming(a.dhash, b.dhash) > limit:
                continue
            # AI embeddings or, without AI, the colour-and-layout vectors: dHash alone can't see colour.
            if a.sha1 in vectors and b.sha1 in vectors and \
                    float(vectors[a.sha1] @ vectors[b.sha1]) < cfg["near_duplicate_embedding_min"]:
                continue
            join(a.id, b.id)
    sets: dict[str, list[Item]] = {}
    for it in items:
        sets.setdefault(root(it.id), []).append(it)
    return [[it.id for it in sorted(group, key=lambda it: (-it.pixels, it.id))]
            for group in sets.values() if len(group) > 1]


def label_text_vectors(clip) -> np.ndarray:
    """One unit vector per label: the mean of its prompt embeddings."""
    rows = []
    for label in load_settings()["labels"]:
        mean = clip.embed_texts(label["prompts"]).mean(axis=0)
        rows.append(mean / np.linalg.norm(mean))
    return np.stack(rows)
