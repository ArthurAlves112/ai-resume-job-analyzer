# Evaluation

**Question:** given a job requirement, can the app tell a resume line that supports it from one that only sounds similar?

**Data:** [`evaluation/pairs.json`](../evaluation/pairs.json) has 24 requirements, each with 2 supporting lines and 2 deliberate distractors (96 pairs). Half set the thresholds; the other half is held out.

Reproduce with `python -m evaluation.evaluate_matching`.

| Method (held-out: 12 requirements, 48 pairs) | AUC | Precision | Recall | F1 | Best line is relevant |
|---|---|---|---|---|---|
| Word overlap | 0.42 | 0.42 | 0.54 | 0.47 | 8% |
| MiniLM only | 0.80 | 0.65 | 0.83 | 0.73 | 67% |
| **MiniLM + named skills (used)** | **0.83** | 0.65 | 0.83 | 0.73 | **75%** |

AUC is the chance that a supporting line scores above a distractor; 0.5 is guessing. Word overlap does worse than guessing because the distractors reuse the requirement's words on purpose.

## Read this before quoting the numbers

- The set is small, written by this project, and harder than real resumes in some ways and easier in others. The gap between MiniLM alone and the combined method is one or two pairs, so it is not conclusive.
- The held-out results were visible while the combining formula was being fixed, so they are slightly optimistic.
- The app uses stricter cut-offs (0.30 partial, 0.40 strong) than the best development F1 (0.20). It compares each requirement with every line, so a loose cut-off would produce many false matches. The table uses the 0.20 cut-off.
- The ATS rubric and overall match score have not been validated against hiring outcomes.
