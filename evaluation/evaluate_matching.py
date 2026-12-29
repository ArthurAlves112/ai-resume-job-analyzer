"""Measure how well requirement-to-evidence matching works.

    python -m evaluation.evaluate_matching

Thresholds are chosen on the development split only and reported on the held-out
split. The set is small and hand-written, so treat results as a sanity check and
a way to compare methods, not as accuracy on real applications.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from resumeai.matching.engine import PARTIAL_EVIDENCE, STRONG_EVIDENCE, requirement_score
from resumeai.nlp.embeddings import MiniLMEmbedder, NgramEmbedder

ITEMS = json.loads((Path(__file__).parent / "pairs.json").read_text(encoding="utf-8"))["items"]


def roc_auc(labels: np.ndarray, scores: np.ndarray) -> float:
    positive, negative = scores[labels == 1], scores[labels == 0]
    wins = (positive[:, None] > negative[None]).sum() + 0.5 * (positive[:, None] == negative[None]).sum()
    return float(wins / (len(positive) * len(negative)))


def precision_recall(labels: np.ndarray, scores: np.ndarray, cut: float) -> tuple[float, float, float]:
    predicted = scores >= cut
    hits = int((predicted & (labels == 1)).sum())
    precision = hits / max(1, int(predicted.sum()))
    recall = hits / max(1, int(labels.sum()))
    return precision, recall, 2 * precision * recall / max(1e-9, precision + recall)


def score_matrix(items: list[dict], method: str) -> tuple[np.ndarray, np.ndarray]:
    """Score every requirement against every line in the split."""
    embedder = NgramEmbedder() if method == "lexical" else MiniLMEmbedder()
    lines = [line for item in items for line in item["relevant"] + item["irrelevant"]]
    vectors = embedder.embed([i["requirement"] for i in items] + lines)
    matrix = np.clip(vectors[: len(items)] @ vectors[len(items) :].T, 0, 1)
    if method == "hybrid":
        matrix = np.array(
            [[requirement_score(item["requirement"], line, float(matrix[r, c]))
              for c, line in enumerate(lines)] for r, item in enumerate(items)]
        )  # fmt: skip
    own = np.zeros_like(matrix, dtype=int)  # 1 relevant, -1 paired distractor
    column = 0
    for row, item in enumerate(items):
        for kind, value in (("relevant", 1), ("irrelevant", -1)):
            for _ in item[kind]:
                own[row, column] = value
                column += 1
    return matrix, own


def evaluate(method: str) -> dict[str, float]:
    dev, dev_own = score_matrix(ITEMS[0::2], method)
    test, test_own = score_matrix(ITEMS[1::2], method)
    dev_labels, dev_scores = (dev_own[dev_own != 0] == 1).astype(int), dev[dev_own != 0]
    labels, scores = (test_own[test_own != 0] == 1).astype(int), test[test_own != 0]
    cut = max(np.arange(0.05, 0.9, 0.01), key=lambda c: precision_recall(dev_labels, dev_scores, c)[2])
    precision, recall, f1 = precision_recall(labels, scores, cut)
    top1 = np.mean([test_own[r, int(test[r].argmax())] == 1 for r in range(len(test))])
    precise = [c for c in np.arange(0.05, 0.9, 0.01) if precision_recall(dev_labels, dev_scores, c)[0] >= 0.95]
    return {
        "dev_threshold": round(float(cut), 2), "dev_strict": round(float(min(precise)), 2) if precise else 1.0,
        "auc": roc_auc(labels, scores), "precision": precision, "recall": recall, "f1": f1, "top1": float(top1),
    }  # fmt: skip


def main() -> None:
    test_items = len(ITEMS[1::2])
    print(f"Held-out split: {test_items} requirements, {test_items * 4} labelled pairs\n")
    print(f"{'method':<10}{'AUC':>7}{'prec.':>8}{'recall':>8}{'F1':>7}{'top-1':>8}{'cut':>7}{'strict':>8}")
    for method in ("lexical", "neural", "hybrid"):
        r = evaluate(method)
        print(f"{method:<10}{r['auc']:>7.3f}{r['precision']:>8.3f}{r['recall']:>8.3f}{r['f1']:>7.3f}"
              f"{r['top1']:>8.3f}{r['dev_threshold']:>7.2f}{r['dev_strict']:>8.2f}")  # fmt: skip
    print(f"\nThresholds used by the app: partial {PARTIAL_EVIDENCE}, strong {STRONG_EVIDENCE}")


if __name__ == "__main__":
    main()
