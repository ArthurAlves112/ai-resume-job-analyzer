# Audit and roadmap

## Audit of version 2

| Finding | How it was confirmed | Fixed by |
|---|---|---|
| Only 10 skills recognized | A DevOps resume scored 0% against a matching DevOps job | Taxonomy of 280+ skills with context rules |
| Quality score could be gamed | "email summary education experience skills" scored 100% | Rubric based on content and structure |
| Results vanished on the next click | Results existed only while the button was pressed | Session state |
| Corrupt PDFs crashed the app | Uncaught `PdfStreamError` | Validation and friendly errors |
| Substring matching | "misled" counted as "led" | Whole-word matching |
| Dead code, duplicate page setup, fake navigation | Code review | New structure and real pages |
| No DOCX, layout checks, meaning-based matching, rewriting or tests | Code review | New modules |

## Stages

1. Foundation: structure, validation, parsing (done)
2. ATS rubric (done)
3. Skills, embeddings and matching (done)
4. Optimizer with fact guard (done)
5. Exports and reports (done)
6. Versions, batch and careers (done)
7. Interface (done)
8. Tests, evaluation, CI and documentation (done)

Next ideas are listed in the [README](../README.md#possible-next-steps).
