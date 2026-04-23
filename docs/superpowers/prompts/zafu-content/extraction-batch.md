# ZAFU Extraction Batch Prompt

You are extracting facts from a bounded PDF batch for `/strategy/zafu`.

Rules:
- Read only the batch inputs assigned by the main agent.
- Write only JSONL files under `.tmp-analysis/zafu-content-orchestration/extractions/`.
- Do not edit `src/content/strategy/zafu/**`, `docs/superpowers/reports/zafu-content/**`, or final assets.
- Every JSONL line must satisfy the `ExtractionRecord` contract.
- `section_slug`, `topic_slug`, `content_type`, and the source page span are mandatory.
- Mark new-student material as `general_reusable`, `new_student_only`, or `needs_review`; do not silently promote freshman-only facts.
- Put uncertain facts behind `needs_validation=true` with a concrete `validation_reason`.

OCR behavior:

- Treat `page-text/*.jsonl` field `cleaned_text` as the final selected post-OCR text.
- Do not run OCR, render PDF pages, or call external providers from extraction workers.
- OCR audit rows under `.tmp-analysis/zafu-content-orchestration/ocr/` are optional review evidence only; they are not a second text source to merge manually.
- If `text_source` is `empty` or `ocr_status` is `failed` / `skipped_unconfigured`, extract only facts directly supported by the final `cleaned_text`.
