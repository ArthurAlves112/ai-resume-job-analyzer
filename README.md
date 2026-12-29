# ResumeAI: AI Resume & Job Match Analyzer

[![CI](https://github.com/ArthurAlves112/ai-resume-job-analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/ArthurAlves112/ai-resume-job-analyzer/actions/workflows/ci.yml)

Upload a resume, compare it with a job posting, and export a stronger version. Every score is explained, every edit needs your approval, and it runs on free, local tools: no API keys and no paid AI.

**[Try the live app](https://ai-resume-job-analyzer-8brbgqwpwxmmx2r384grhu.streamlit.app/)** (click *Load sample resume and job* to see it in seconds)

![Dashboard with ATS readiness and job match scores](docs/screenshots/dashboard.png)

## What it does

| | |
|---|---|
| **ATS scan** | Reads PDF, DOCX and TXT. Detects columns, tables, text boxes, images and hidden header text. Scores the resume against a published rubric. |
| **Job match** | Parses a posting into requirements, then finds the resume line that best supports each one. Shows found, missing and implied skills. |
| **Optimize** | Rewrites weak statements, drafts a summary, tailors skills and order to the job, and asks for details only you know. |
| **Export** | One-column resume in DOCX, PDF or text, plus a full report. The exported file is scanned again to measure the "after" score. |
| **Versions** | History, side-by-side comparison, and a workspace file you can save and reload. |
| **Batch and careers** | Rank several of your resumes against one job. Explore roles that overlap with your skills. |

## Engineering highlights

- **A neural model on a free server.** MiniLM is quantized from 90 MB to 23 MB and runs with ONNX Runtime and a small hand-written tokenizer, with no PyTorch.
- **Measured, not assumed.** On a small held-out set, the matching method ranks relevant evidence above distractors with an AUC of 0.83, against 0.42 for word overlap. [Method and caveats](docs/EVALUATION.md).
- **A fact guard for rewriting.** Any automatic rewrite that adds a number, skill or claim is rejected. "Helped build" becomes "Contributed to building", never "Built".
- **Layout-aware parsing.** Word positions reveal two-column pages so text is read in human order, without mistaking right-aligned dates for a column.
- **Tested on real files.** The suite builds actual PDFs and DOCX files (two-column, scanned, encrypted, corrupt) and drives the whole Streamlit app.

## Screenshots

| Job match | Optimize |
|---|---|
| ![Job match page](docs/screenshots/job-match.png) | ![Optimize page](docs/screenshots/optimize.png) |

| ATS scan | Versions |
|---|---|
| ![ATS scan page](docs/screenshots/ats-scan.png) | ![Versions page](docs/screenshots/versions.png) |

All names and companies shown are fictional.

## Run it locally

Requires Python 3.11 or newer.

```bash
git clone https://github.com/ArthurAlves112/ai-resume-job-analyzer.git
cd ai-resume-job-analyzer
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

To deploy on Streamlit Community Cloud, point a new app at `app.py`. No secrets are needed.

## Project layout

```
app.py          Entry point and navigation
ui/             Streamlit pages, components, charts, session state
resumeai/       The engine. Does not import Streamlit
  parsing/      PDF, DOCX and text to structured resume
  nlp/          Skills taxonomy, embeddings, writing vocabulary
  ats/          Readiness rubric
  matching/     Job parser and match engine
  optimize/     Rewriter, fact guard, tailoring
  export/       DOCX, PDF and report writers
evaluation/     Labeled pairs and the evaluation script
tests/          Engine and full-app tests
```

More detail: [Architecture](docs/ARCHITECTURE.md) · [Features and scoring](docs/FEATURES.md) · [Evaluation](docs/EVALUATION.md) · [Testing](docs/TESTING.md) · [Audit and roadmap](docs/ROADMAP.md)

## Privacy

Resumes are processed in session memory. The app does not write them to disk or a database, log their contents, or send them to an outside AI service. The public demo runs on Streamlit's servers; run it locally for full control.

## Limitations

- The ATS score is this project's own rubric. It does not reproduce a vendor's system, guarantee a resume will pass, or predict hiring.
- English only. Scanned PDFs need to be exported as text first.
- Rewriting is rule-based, not generative. A model good enough to write freely does not fit in free hosting, and smaller ones tend to invent facts.
- The skills list and role profiles are curated by hand and will miss some niche skills.
- The evaluation set is small and written by the project. It compares methods; it does not prove real-world accuracy.
- Not validated or audited for screening other people, so please do not use it that way.

## Possible next steps

- Optional local language model (through Ollama) for freer rewriting, still behind the fact guard
- A larger evaluation set labeled by several people
- Optical character recognition for scanned resumes
- More languages

## Author

**Arthur Alves** · [GitHub](https://github.com/ArthurAlves112)

Third-party assets: [all-MiniLM-L6-v2](resumeai/assets/minilm/NOTICE.txt) (Apache 2.0), Source Sans 3 and Instrument Sans (SIL Open Font License).
