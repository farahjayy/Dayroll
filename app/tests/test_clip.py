"""CLIP text padding (always runs) and the real model on synthetic pictures (runs only when it is installed)."""
import numpy as np
import pytest
from PIL import Image, ImageDraw

from eventsorter import clip, grouping

END = 49407


def test_short_text_is_padded_with_a_matching_mask():
    ids, mask = clip.pad_tokens([49406, 320, END])
    assert len(ids) == len(mask) == clip.TEXT_LENGTH
    assert ids[:3] == [49406, 320, END] and set(ids[3:]) == {clip.PAD_ID}
    assert mask[:3] == [1, 1, 1] and sum(mask) == 3


def test_long_text_is_cut_but_keeps_its_closing_token():
    ids, mask = clip.pad_tokens([49406] + [320] * 200 + [END])
    assert len(ids) == clip.TEXT_LENGTH and ids[-1] == END and sum(mask) == clip.TEXT_LENGTH


@pytest.fixture(scope="module")
def model():
    if not clip.is_installed():
        pytest.skip("AI model not downloaded")
    return clip.Clip()


def scene(sky, grass, shift=0):
    image = Image.new("RGB", (320, 240), sky)
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 150 + shift, 320, 240], fill=grass)
    draw.ellipse([240, 20, 280, 60], fill=(255, 220, 60))
    return image


def plate():
    image = Image.new("RGB", (320, 240), (120, 80, 50))
    draw = ImageDraw.Draw(image)
    draw.ellipse([70, 45, 250, 200], fill=(240, 240, 240))
    draw.ellipse([110, 80, 210, 165], fill=(210, 150, 60))
    return image


def test_pictures_become_unit_vectors_and_near_copies_score_highest(model):
    vectors = model.embed_images([scene((120, 180, 240), (70, 150, 60)),
                                  scene((125, 185, 238), (72, 148, 62), shift=2), plate()])
    assert vectors.shape == (3, 512) and np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-3)
    assert vectors[0] @ vectors[1] > 0.95 > vectors[0] @ vectors[2]


def test_text_vectors_are_unit_length_whatever_the_text_length(model):
    vectors = model.embed_texts(["a selfie", "word " * 200])
    assert vectors.shape == (2, 512) and np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-3)


def test_a_plate_is_labelled_as_food_among_all_labels(model):
    names = [label["name"] for label in grouping.load_settings()["labels"]]
    scores = grouping.label_text_vectors(model) @ model.embed_images([plate()])[0]
    assert names[int(np.argmax(scores))] == "Food & drinks"
