"""Local sentence embeddings: all-MiniLM-L6-v2, 8-bit, run with ONNX Runtime.

The model ships with the repository, so nothing is downloaded and no text ever
leaves the server. If ONNX Runtime cannot load, a character n-gram comparison
takes over and the UI says so.
"""

from __future__ import annotations

import logging
import re
import threading
import unicodedata
import zlib
from functools import lru_cache
from pathlib import Path

import numpy as np

_DIR = Path(__file__).parent.parent / "assets" / "minilm"
_MAX_TOKENS = 128
_TOKEN = re.compile(r"[^\W_]+|[^\w\s]|_")
log = logging.getLogger(__name__)


class WordPieceTokenizer:
    """The standard BERT (uncased) tokenizer in a few lines."""

    def __init__(self, vocab_path: Path) -> None:
        tokens = vocab_path.read_text(encoding="utf-8").rstrip("\n").split("\n")
        self.vocab = {token: index for index, token in enumerate(tokens)}

    def pieces(self, text: str) -> list[str]:
        text = "".join(
            c for c in unicodedata.normalize("NFD", text.lower())
            if unicodedata.category(c) != "Mn"
        )  # fmt: skip
        out: list[str] = []
        for word in _TOKEN.findall(text):
            start, parts = 0, []
            while start < len(word):
                end = len(word)
                prefix = "##" if start else ""
                while end > start and prefix + word[start:end] not in self.vocab:
                    end -= 1
                if end == start:
                    parts = ["[UNK]"]
                    break
                parts.append(prefix + word[start:end])
                start = end
            out.extend(parts)
        return out

    def encode(self, text: str) -> list[int]:
        body = [self.vocab[p] for p in self.pieces(text)[: _MAX_TOKENS - 2]]
        return [self.vocab["[CLS]"], *body, self.vocab["[SEP]"]]


class MiniLMEmbedder:
    name = "MiniLM neural embeddings (local)"

    def __init__(self) -> None:
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.log_severity_level = 3
        self._session = ort.InferenceSession(
            str(_DIR / "model-int8.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self._tokenizer = WordPieceTokenizer(_DIR / "vocab.txt")

    def embed(self, texts: list[str]) -> np.ndarray:
        """One unit vector per text.

        Texts run one at a time: 8-bit models pick their rounding scale per
        batch, so batching would make a line's score depend on its neighbours.
        """
        unique = {text: row for row, text in enumerate(dict.fromkeys(texts))}
        vectors = np.zeros((len(unique), 384), dtype=np.float32)
        for text, row in unique.items():
            ids = np.array([self._tokenizer.encode(text)], dtype=np.int64)
            inputs = {
                "input_ids": ids, "attention_mask": np.ones_like(ids), "token_type_ids": np.zeros_like(ids),
            }  # fmt: skip
            pooled = self._session.run(None, inputs)[0][0].mean(axis=0)
            vectors[row] = pooled / np.linalg.norm(pooled)
        return vectors[[unique[text] for text in texts]]


class NgramEmbedder:
    """Dependency-free fallback: hashed character trigrams plus whole words."""

    name = "Text-overlap fallback (neural model unavailable)"

    def embed(self, texts: list[str]) -> np.ndarray:
        result = np.zeros((len(texts), 4096), dtype=np.float32)
        for row, text in enumerate(texts):
            for word in re.findall(r"[a-z0-9+#]+", text.lower()):
                padded = f" {word} "
                grams = [padded[i : i + 3] for i in range(len(padded) - 2)] + [word, word]
                for gram in grams:
                    result[row, zlib.crc32(gram.encode()) % 4096] += 1
        norms = np.linalg.norm(result, axis=1, keepdims=True)
        return result / np.maximum(norms, 1e-9)


_lock = threading.Lock()


@lru_cache(maxsize=1)
def _load() -> MiniLMEmbedder | NgramEmbedder:
    try:
        return MiniLMEmbedder()
    except Exception as error:
        log.warning("Neural model unavailable (%s); using fallback.", type(error).__name__)
        return NgramEmbedder()


def get_embedder() -> MiniLMEmbedder | NgramEmbedder:
    with _lock:  # one shared model, even if two visitors arrive together
        return _load()


def similarity(left: list[str], right: list[str]) -> np.ndarray:
    """Cosine similarity matrix with one row per left text."""
    if not left or not right:
        return np.zeros((len(left), len(right)), dtype=np.float32)
    vectors = get_embedder().embed([*left, *right])
    return np.clip(vectors[: len(left)] @ vectors[len(left) :].T, 0, 1)
