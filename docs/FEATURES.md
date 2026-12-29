# Features and scoring

## ATS readiness

`score = points earned / points available`. Checks that cannot be measured are left out. The rules are in [`resumeai/ats/analyzer.py`](../resumeai/ats/analyzer.py).

| Group | Checks (points) |
|---|---|
| File parsing | Single column (10), no tables (6), no images (4), legible font size (3). DOCX only: no text boxes (4), nothing vital in header or footer (4) |
| Structure | Core sections (12), email (5), dates (4), phone (3), conventional headings (3), summary (3), professional link (2) |
| Content strength | Measurable results (12), strong opening verbs (10), no weak phrasing (8), specific language (4), varied wording (4) |
| Readability | Length (10), scannable statements (5), bullets (4), no first person (2), few buzzwords (2), plain characters (2) |

The weights are judgment calls based on common resume guidance. They were not learned from hiring data.

## Job match

| Part | Weight | How it is scored |
|---|---|---|
| Required skills | 45% | Shown in your work 100%, only listed 85%, implied by a related tool 70% |
| Requirement evidence | 25% | Strong 1, partial 0.5, not found 0; preferred requirements count half |
| Preferred skills | 10% | Same credit as required skills |
| Experience and education | 10% | Dated years against years asked; degree level against the minimum |
| Keywords | 10% | Recurring terms the skills list does not cover |

If a posting does not mention a part, its weight is shared among the others. "PyTorch or TensorFlow" needs only one. Overlapping jobs are not counted twice.

## Optimize

- Duty language becomes action: "Responsible for managing" → "Managed".
- Shared work stays shared: "Helped build" → "Contributed to building".
- If a line cannot be rewritten safely, you get verb ideas and a question instead.
- Missing skills are added only if you confirm you have them.
- Contact details hidden in a Word header move into the body.

## Changes from version 2

Everything from version 2 is still here: PDF upload, paste, the sample, quality checks, writing feedback, skill breakdown, text report and Clear all. The scores themselves changed, because the old ones covered 10 skills and could reach 100% from section names alone.
