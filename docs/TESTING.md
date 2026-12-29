# Testing

```bash
pip install -r requirements-dev.txt
pytest                                    # everything
pytest --cov                              # with engine coverage
ruff check .                              # style and common bugs
python -m evaluation.evaluate_matching    # matching quality
```

| File | Covers |
|---|---|
| `test_parsing.py` | Two-column, scanned, encrypted, corrupt and oversized files; sections; dates |
| `test_skills.py` | Ambiguous names (R, C, Go), the model, the fallback |
| `test_ats.py` | Rubric arithmetic, keyword stuffing, fair before-and-after |
| `test_matching.py` | Job parsing, transparent weights, alternatives, evaluation floor |
| `test_optimize.py` | Rewrites, blocked inventions, approval of every change |
| `test_export_and_workspace.py` | Exports read back by our own parser, damaged workspace files |
| `test_app.py` | The real app: every page, navigation, errors, Clear all |

Fixtures build real PDF and DOCX files in memory, so no resume is stored in the repository. GitHub Actions runs the suite on Python 3.11, 3.12 and 3.13.
