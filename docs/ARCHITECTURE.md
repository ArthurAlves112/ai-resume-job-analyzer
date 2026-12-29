# Architecture

```mermaid
flowchart LR
  F[PDF, DOCX, TXT or text] --> S[security: validate]
  S --> P[parsing: text, layout, sections]
  P --> A[ats: rubric]
  J[Job posting] --> JP[matching: job parser]
  P --> M[matching: engine]
  JP --> M
  N[nlp: skills and embeddings] --> M
  P --> O[optimize: rewrite, fact guard, tailor]
  JP --> O
  O --> E[export: DOCX, PDF]
  E -->|scanned again| P
  A --> R[export: report]
  M --> R
```

`resumeai/` is plain Python and never imports Streamlit. `ui/` displays results and holds session state. `resumeai/pipeline.py` joins the steps, so the same workflow runs from the app, a script or a test:

```python
from resumeai.parsing.loader import load_resume
from resumeai.pipeline import run_analysis

result = run_analysis(load_resume("resume.pdf", open("resume.pdf", "rb").read()), job_text)
print(result.ats.score, result.match.score)
```

## Decisions

**Why a small bundled model instead of a chatbot API?** Hosted models cost money and would send resumes to a third party. MiniLM turns a sentence into 384 numbers that capture its meaning, so two sentences can be compared even when they share no words. Shipping it in the repository adds 23 MB but means no download can fail at startup.

**Why combine it with a skills list?** To the model, "Java" and "Python" look alike, because both are programming languages. A list settles exact facts; the model handles paraphrases.

**Why run texts one at a time?** An 8-bit model picks its rounding scale per batch. In a batch, a line's score changed slightly depending on its neighbors. One at a time, the same text always gets the same score.

**Why rules for rewriting?** Rules are predictable and can be checked. Every result also passes `fact_guard.py`.

**Why scan the exported file again?** So the "after" score is a measurement of the file you download. Before and after are compared only on checks that apply to both.

**Why session memory only?** Resumes are personal. Streamlit's shared cache is also avoided for resume data, because it is shared between visitors.

## Security

Uploads are checked for size, extension, real file type, page count and unpacked size. All user text is escaped in one module, `ui/components.py`. Unexpected errors log only their type. CSV cells are protected against formula injection. Workspace files are plain JSON, and their scores are recalculated on load.
