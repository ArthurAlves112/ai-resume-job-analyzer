import json
from pathlib import Path

import numpy as np
import pytest

from resumeai.career import role_profiles
from resumeai.nlp import embeddings
from resumeai.nlp.skills import all_skills, are_alternatives, extract_skills, inferred_skills


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Kubernetes, Docker, AWS, Terraform", {"Kubernetes", "Docker", "AWS", "Terraform"}),
        ("Languages: Python, R, C, C++, C#, Go", {"Python", "R", "C", "C++", "C#", "Go"}),
        ("JavaScript only", {"JavaScript"}),  # must not also report Java
        ("problem-solving and problem solving", {"Problem Solving"}),
        ("node.js / express.js", {"Node.js", "Express.js"}),
        ("R&D lead. Go above and beyond. Vitamin C daily. You will excel here.", set()),
        ("We react swiftly and express interest in rest", set()),
        ("Contact me@python.org", set()),
        ("Weekly sales reports for sales managers", set()),
    ],
)
def test_extraction(text, expected):
    assert set(extract_skills(text)) == expected


def test_inference_records_its_source():
    assert inferred_skills(["PostgreSQL"])["SQL"] == "PostgreSQL"
    assert "Python" not in inferred_skills(["Python", "Pandas"])  # already explicit


def test_alternatives():
    assert are_alternatives("PyTorch, Keras or TensorFlow", ["PyTorch", "Keras", "TensorFlow"])
    assert not are_alternatives("Python and SQL", ["Python", "SQL"])


def test_data_files_reference_known_skills():
    known = set(all_skills())
    raw = json.loads((Path(embeddings.__file__).parent.parent / "data" / "skills.json").read_text("utf-8"))
    names = {s for k, v in raw["implies"].items() for s in [k, *v]}
    names |= {s for p in role_profiles().values() for s in p["core"] + p["extra"]}
    assert names <= known


def test_neural_model_loads_and_understands_paraphrase():
    model = embeddings.get_embedder()
    assert isinstance(model, embeddings.MiniLMEmbedder)
    a, b, c = model.embed(["Taught children to read", "Tutored young students in literacy", "Repaired diesel engines"])
    assert np.isclose(np.linalg.norm(a), 1, atol=1e-5)
    assert a @ b > a @ c + 0.2


def test_a_text_scores_the_same_in_any_company():
    model = embeddings.get_embedder()
    texts = ["short", "a much longer sentence about data pipelines and reporting tools", "medium length text"]
    together = model.embed(texts)
    alone = np.vstack([model.embed([t]) for t in texts])
    assert np.allclose(together, alone, atol=1e-5)


def test_fallback_is_used_and_labelled_when_model_is_missing(monkeypatch):
    embeddings._load.cache_clear()
    monkeypatch.setattr(embeddings, "MiniLMEmbedder", lambda: (_ for _ in ()).throw(OSError("missing")))
    try:
        assert "fallback" in embeddings.get_embedder().name
        assert embeddings.similarity(["sales report"], ["sales reports", "xyz"])[0].argmax() == 0
    finally:
        embeddings._load.cache_clear()
