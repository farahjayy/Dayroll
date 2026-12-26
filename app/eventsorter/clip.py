"""Local CLIP (ONNX, quantized) for picture similarity and zero-shot labels.

The model is downloaded once, only when the user clicks "Download" in the app, from a pinned
revision, and every file is checked against its known checksum. After that everything is offline.
"""
import hashlib
import logging
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image

from .config import data_dir

log = logging.getLogger(__name__)

MODEL_KEY = "clip-vit-b32-quantized"
_REPO = "https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523"
IMAGE_SIZE = 224
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
TEXT_LENGTH = 77
PAD_ID = 49407
BATCH = 16
_CHUNK = 1024 * 256


@dataclass(frozen=True)
class ModelFile:
    name: str
    url_path: str
    size: int
    sha256: str | None = None  # LFS files
    git_sha1: str | None = None  # small files stored directly in git


MODEL_FILES = (
    ModelFile("vision.onnx", "onnx/vision_model_quantized.onnx", 89_117_001,
              sha256="583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299"),
    ModelFile("text.onnx", "onnx/text_model_quantized.onnx", 64_504_507,
              sha256="73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a"),
    ModelFile("tokenizer.json", "tokenizer.json", 2_224_119,
              git_sha1="bc1f77d20440541dd073ebae6f6c401087c7d34e"),
)
DOWNLOAD_BYTES = sum(f.size for f in MODEL_FILES)


def model_dir() -> Path:
    return data_dir() / "models" / MODEL_KEY


def embeddings_dir() -> Path:
    return data_dir() / "cache" / "embeddings" / MODEL_KEY


def is_installed(folder: Path | None = None) -> bool:
    folder = folder or model_dir()
    return all((folder / f.name).is_file() and (folder / f.name).stat().st_size == f.size for f in MODEL_FILES)


def checksum_ok(path: Path, spec: ModelFile) -> bool:
    digest = hashlib.sha256() if spec.sha256 else hashlib.sha1(f"blob {spec.size}\0".encode())  # git blob hash
    with path.open("rb") as handle:
        while chunk := handle.read(_CHUNK * 4):
            digest.update(chunk)
    return digest.hexdigest() == (spec.sha256 or spec.git_sha1)


def download(progress: Callable[[int, int], None] | None = None, folder: Path | None = None) -> Path:
    """Fetch the model files (about 149 MB). Raises RuntimeError if a checksum doesn't match."""
    folder = folder or model_dir()
    folder.mkdir(parents=True, exist_ok=True)
    done = 0
    for spec in MODEL_FILES:
        target = folder / spec.name
        if target.is_file() and target.stat().st_size == spec.size and checksum_ok(target, spec):
            done += spec.size
            continue
        partial = target.with_suffix(target.suffix + ".part")
        with urllib.request.urlopen(f"{_REPO}/{spec.url_path}", timeout=60) as response, partial.open("wb") as out:
            while chunk := response.read(_CHUNK):
                out.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, DOWNLOAD_BYTES)
        if not checksum_ok(partial, spec):
            partial.unlink(missing_ok=True)
            raise RuntimeError(f"The downloaded {spec.name} didn't match its checksum, so it was thrown away.")
        partial.replace(target)
    return folder


def preprocess(image: Image.Image) -> np.ndarray:
    """CLIP input: shortest side 224 (bicubic), centre crop 224, normalise. Returns (3, 224, 224)."""
    rgb = image.convert("RGB")
    w, h = rgb.size
    scale = IMAGE_SIZE / min(w, h)
    rgb = rgb.resize((max(IMAGE_SIZE, round(w * scale)), max(IMAGE_SIZE, round(h * scale))),
                     Image.Resampling.BICUBIC)
    w, h = rgb.size
    left, top = (w - IMAGE_SIZE) // 2, (h - IMAGE_SIZE) // 2
    rgb = rgb.crop((left, top, left + IMAGE_SIZE, top + IMAGE_SIZE))
    pixels = (np.asarray(rgb, dtype=np.float32) / 255.0 - MEAN) / STD
    return pixels.transpose(2, 0, 1)


def unit_rows(rows: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(rows, axis=-1, keepdims=True)
    return rows / np.where(norms == 0, 1, norms)


def pad_tokens(ids: list[int]) -> tuple[list[int], list[int]]:
    """Cut to TEXT_LENGTH (keeping the closing end-of-text token) or pad up to it, with a matching mask."""
    if len(ids) > TEXT_LENGTH:
        ids = ids[:TEXT_LENGTH - 1] + [ids[-1]]
    padding = TEXT_LENGTH - len(ids)
    return ids + [PAD_ID] * padding, [1] * len(ids) + [0] * padding


class Clip:
    """Loaded model. Create once per scan; loading takes a second or two."""

    def __init__(self, folder: Path | None = None):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        folder = folder or model_dir()
        options = ort.SessionOptions()
        options.log_severity_level = 3
        providers = ["CPUExecutionProvider"]
        self._vision = ort.InferenceSession(str(folder / "vision.onnx"), options, providers=providers)
        self._text = ort.InferenceSession(str(folder / "text.onnx"), options, providers=providers)
        tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        # tokenizers 1.x needs .compile() before encoding; 0.x encodes directly. Padding is done by hand below.
        self._tokenizer = tokenizer.compile() if hasattr(tokenizer, "compile") else tokenizer

    @staticmethod
    def _output(session, wanted: str) -> str:
        outputs = [o.name for o in session.get_outputs()]
        return wanted if wanted in outputs else outputs[0]

    def embed_images(self, images: list[Image.Image]) -> np.ndarray:
        batch = np.stack([preprocess(im) for im in images])
        out = self._output(self._vision, "image_embeds")
        return unit_rows(self._vision.run([out], {"pixel_values": batch})[0])

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        rows = [pad_tokens(e.ids) for e in self._tokenizer.encode_batch(texts)]
        feeds = {"input_ids": np.array([ids for ids, _ in rows], dtype=np.int64)}
        if "attention_mask" in {i.name for i in self._text.get_inputs()}:
            feeds["attention_mask"] = np.array([mask for _, mask in rows], dtype=np.int64)
        out = self._output(self._text, "text_embeds")
        return unit_rows(self._text.run([out], feeds)[0])


def cached_image_embeddings(
    clip: Clip, items: list[tuple[str, Path]], progress: Callable[[int, int], None] | None = None,
    cache: Path | None = None,
) -> dict[str, np.ndarray]:
    """Embeddings for (sha1, thumbnail) pairs, cached as .npy files by SHA-1."""
    cache = cache or embeddings_dir()
    cache.mkdir(parents=True, exist_ok=True)
    result: dict[str, np.ndarray] = {}
    todo = []
    for sha1, thumb in items:
        hit = cache / f"{sha1}.npy"
        if hit.is_file():
            result[sha1] = np.load(hit)
        elif sha1 not in {s for s, _ in todo}:
            todo.append((sha1, thumb))
    for start in range(0, len(todo), BATCH):
        chunk = todo[start:start + BATCH]
        images = []
        for _, thumb in chunk:
            with Image.open(thumb) as im:
                images.append(im.convert("RGB"))
        for (sha1, _), vector in zip(chunk, clip.embed_images(images)):
            np.save(cache / f"{sha1}.npy", vector)
            result[sha1] = vector
        if progress:
            progress(min(len(items), len(result)), len(items))
    return result
