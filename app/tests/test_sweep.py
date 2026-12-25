"""PhotoSweep on synthetic files in a temp folder: real moves into keep/ delete/ maybe/, never deletes."""
import shutil

import pillow_heif
import pytest
from PIL import Image, ImageDraw

from conftest import make_jpeg
from eventsorter import sweep
from eventsorter.features import grey_grid

pillow_heif.register_heif_opener()


@pytest.fixture
def folder(tmp_path):
    root = tmp_path / "Camera roll"
    root.mkdir()
    for n, color in enumerate([(200, 50, 50), (50, 200, 50), (50, 50, 200)]):
        make_jpeg(root / f"p{n}.jpg", color=color)
    (root / "notes.txt").write_text("not a photo")
    return root


def test_open_lists_only_media_directly_in_the_folder(folder):
    (folder / "keep").mkdir()
    make_jpeg(folder / "keep" / "old.jpg")
    session = sweep.open_sort(str(folder))
    assert [f["name"] for f in session.summary()["files"]] == ["p0.jpg", "p1.jpg", "p2.jpg"]


def test_open_refuses_missing_or_empty_folders(tmp_path):
    with pytest.raises(sweep.SweepError):
        sweep.open_sort(str(tmp_path / "nope"))
    with pytest.raises(sweep.SweepError, match="No photos"):
        sweep.open_sort(str(tmp_path))


def test_swipe_moves_for_real_and_undo_puts_it_back(folder):
    session = sweep.open_sort(str(folder))
    assert session.move(0, "delete")["remaining"] == 2
    assert (folder / "delete" / "p0.jpg").is_file() and not (folder / "p0.jpg").exists()
    session.move(1, "keep")
    session.move(2, "maybe")
    assert session.undo_last()["index"] == 2
    assert (folder / "p2.jpg").is_file()
    session.undo_last()
    session.undo_last()
    assert sorted(p.name for p in folder.glob("*.jpg")) == ["p0.jpg", "p1.jpg", "p2.jpg"]
    with pytest.raises(sweep.SweepError, match="Nothing to undo"):
        session.undo_last()


def test_swipe_rejects_bad_targets_and_double_moves(folder):
    session = sweep.open_sort(str(folder))
    with pytest.raises(sweep.SweepError):
        session.move(0, "../outside")
    with pytest.raises(sweep.SweepError):
        session.move(99, "keep")
    session.move(0, "keep")
    with pytest.raises(sweep.SweepError, match="already"):
        session.move(0, "delete")


def test_name_clash_in_target_folder_never_overwrites(folder):
    (folder / "delete").mkdir()
    make_jpeg(folder / "delete" / "p0.jpg", color=(1, 2, 3))
    session = sweep.open_sort(str(folder))
    session.move(0, "delete")
    assert sorted(p.name for p in (folder / "delete").iterdir()) == ["p0 (2).jpg", "p0.jpg"]


def picture(size=(400, 800)) -> Image.Image:
    im = Image.linear_gradient("L").resize(size).convert("RGB")
    draw = ImageDraw.Draw(im)
    draw.ellipse((60, 200, 340, 480), fill=(240, 120, 60))
    draw.rectangle((100, 560, 300, 700), fill=(40, 90, 200))
    return im


def test_dedupe_finds_exact_resized_and_cropped_copies_across_folders(tmp_path):
    a, b = tmp_path / "account A", tmp_path / "account B"
    a.mkdir()
    b.mkdir()
    original = picture()
    original.save(a / "original.jpg", quality=95)
    shutil.copy(a / "original.jpg", b / "copy.jpg")
    original.resize((200, 400)).save(b / "small.jpg", quality=80)
    original.crop((0, 40, 400, 800)).save(b / "screenshot.png")  # status bar trimmed
    Image.new("RGB", (300, 300), (10, 200, 10)).save(a / "unrelated.jpg")

    session = sweep.scan_dedupe([str(a), str(b), str(a)])  # a repeated folder is ignored
    assert len(session.groups) == 1
    group = session.groups[0]
    tiers = {it["name"]: it["tier"] for it in group["items"]}
    assert tiers["original.jpg"] == tiers["copy.jpg"] == "exact"
    assert tiers["small.jpg"] == "high" and tiers["screenshot.png"] in {"high", "possible"}
    keeper = next(it for it in group["items"] if it["id"] == group["suggested"])
    assert keeper["name"] == "original.jpg"  # biggest picture (first of the two equal ones)

    assert sweep.confirm_group(session, 0, group["suggested"])["moved"] == 3
    assert sorted(p.name for p in (b / "delete").iterdir()) == ["copy.jpg", "screenshot.png", "small.jpg"]
    assert (a / "original.jpg").is_file() and (a / "unrelated.jpg").is_file()
    with pytest.raises(sweep.SweepError, match="already"):
        sweep.confirm_group(session, 0, group["suggested"])


def test_dedupe_confirm_validates_choices(tmp_path):
    picture().save(tmp_path / "x.jpg")
    shutil.copy(tmp_path / "x.jpg", tmp_path / "y.jpg")
    session = sweep.scan_dedupe([str(tmp_path)])
    with pytest.raises(sweep.SweepError):
        sweep.confirm_group(session, 5, "d00001")
    with pytest.raises(sweep.SweepError, match="Pick"):
        sweep.confirm_group(session, 0, "zzz")
    with pytest.raises(sweep.SweepError):
        sweep.scan_dedupe([str(tmp_path / "missing")])


def test_crop_check_scores_a_real_crop_lower_than_a_different_picture():
    original = picture()
    big = sweep.DedupeItem("a", None, "1", 400, 800, None, grey_grid(original))
    crop = sweep.DedupeItem("b", None, "2", 400, 760, None, grey_grid(original.crop((0, 40, 400, 800))))
    flipped = original.transpose(Image.Transpose.FLIP_TOP_BOTTOM).crop((0, 0, 400, 760))
    other = sweep.DedupeItem("c", None, "3", 400, 760, None, grey_grid(flipped))
    assert sweep.best_offset_diff(crop, big) < sweep.CROP_DIFF_MAX < sweep.best_offset_diff(other, big)


def test_heic_is_converted_for_the_browser_and_jpeg_is_not(tmp_path):
    Image.new("RGB", (50, 40), (1, 2, 3)).save(tmp_path / "a.heic", "HEIF")
    make_jpeg(tmp_path / "b.jpg")
    assert sweep.display_image(tmp_path / "a.heic")[:2] == b"\xff\xd8"
    assert sweep.display_image(tmp_path / "b.jpg") is None
