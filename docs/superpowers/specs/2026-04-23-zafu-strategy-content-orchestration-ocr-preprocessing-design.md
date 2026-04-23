# ZAFU OCR Preprocessing Design

Date: 2026-04-23
Status: Implementation-ready

## Scope

This document defines a targeted OCR enhancement for Stage 2 of the ZAFU content orchestration pipeline. It is a focused supplement to `docs/superpowers/specs/2026-04-23-zafu-strategy-content-orchestration-design.md` and does not change the overall module structure, downstream extraction contracts, or final content ownership rules.

The goal is to improve page-text quality before formal extraction begins by combining native PDF text extraction with selective OCR on suspicious pages. The goal is not to replace the full pipeline with OCR-first processing, and it is not to introduce a second manual preprocessing stage for operators to remember.

## Chosen Approach

Use a hybrid Stage 2 pipeline:

1. Run native PDF text extraction for every page.
2. Clean and classify the native text.
3. Automatically trigger OCR for suspicious pages during `extract-page-text`.
4. Select the best final text deterministically.
5. Write both the final `page-text` output and OCR audit artifacts under `.tmp-analysis/zafu-content-orchestration/`.

This keeps `extract-page-text` as the only deterministic entry point before semantic extraction while still making OCR auditable and reviewable.

Rejected alternatives:

- Full-page OCR for every PDF page is easier to describe but too expensive and too noisy for pages that already have good native text.
- A separate `pre-ocr` command adds operator burden and creates a failure mode where formal extraction starts without the OCR pass.
- Manual OCR after `ocr_required` tagging is too late for this workflow because the user explicitly wants OCR completed before formal extraction.

## Processing Flow

Each page follows this sequence:

1. Extract native text from the PDF page.
2. Clean recurring watermark and export noise.
3. Run initial deterministic classification on the native result.
4. If the page is suspicious, render the page to an OCR image and call the OCR model.
5. Clean the OCR output with the same text-cleaning rules.
6. Choose `native`, `ocr`, `merged`, or `empty` as the final text source.
7. Write the final page record to `page-text/` and the OCR audit row to `ocr/`.

This means downstream extraction workers continue to read only `page-text/*.jsonl`. They do not need to consume OCR audit files.

## OCR Trigger Rules

OCR must be attempted automatically when any of these conditions is true:

- Native cleaned text is empty.
- Native cleaned text contains fewer than 80 non-whitespace characters.
- Initial classification marks the page as `ocr_required` or `image_only`.
- Native text quality collapses after noise removal, indicating that export junk or watermark text dominates the page.

OCR should not be attempted when deterministic heuristics can confidently classify the page as a decorative or irrelevant visual with no extraction value.

## Final Text Selection Rules

Selection stays deterministic and conservative:

- Use `native` when the native cleaned text is already usable and OCR does not provide a meaningful improvement.
- Use `ocr` when OCR clearly improves coverage and character quality.
- Use `merged` only when deterministic de-duplication can combine complementary native and OCR fragments without inventing text.
- Use `empty` when neither source yields usable extraction text.

`cleaned_text` in the final `page-text` record always stores the selected text that downstream workers consume.

`text_status` reflects the post-OCR result, not only the initial suspicion state. A page may begin as a likely OCR candidate and still end as `clean_text` once OCR succeeds.

## Artifact Layout

Stage 2 adds these focused intermediate outputs:

```text
.tmp-analysis/zafu-content-orchestration/
  page-text/
  ocr/
  ocr-renders/
```

Rules:

- `page-text/` remains the only text-input contract for downstream extraction.
- `ocr/` stores per-page OCR audit rows for every processed source, including pages that did not trigger OCR.
- `ocr-renders/` stores only the page images actually sent to the OCR model.

Rendered OCR image filenames must use:

- `{source_id}-p{page}.png`

OCR audit files must use:

- `ocr/{source_id}.jsonl`

## Page-Text Record Extensions

The final `page-text` record keeps existing fields and adds OCR provenance:

- `native_cleaned_char_count`
- `ocr_cleaned_char_count`
- `text_source`: `native|ocr|merged|empty`
- `ocr_attempted`
- `ocr_status`: `not_needed|used|fallback_native|failed|skipped_unconfigured`
- `ocr_audit_rel_path`

These additions preserve backward compatibility for downstream consumers because `cleaned_text` remains the final selected text field.

## OCR Audit Record Contract

Each OCR audit row must contain:

- `source_id`
- `source_file`
- `page_number`
- `trigger_reasons`
- `render_rel_path`
- `native_raw_text`
- `native_cleaned_text`
- `ocr_raw_text`
- `ocr_cleaned_text`
- `selected_text_source`
- `selected_text`
- `model`
- `base_url`
- `interface`: `chat.completions`
- `status`: `not_needed|used|fallback_native|failed|skipped_unconfigured`
- `error_message`

Security rule:

- Never write `OPENAI_API_KEY` into audit artifacts.

## OpenAI-Compatible OCR Integration

OCR uses an OpenAI-compatible SDK configuration rather than a provider-specific API shape.

Required environment variables:

- `OPENAI_API_KEY`
- `OPENAI_BASE_URL`
- `OPENAI_MODEL`

Implementation rules:

- Use the Python `openai` SDK in compatibility mode with `OpenAI(api_key=..., base_url=...)`.
- Use the compatibility-oriented `chat.completions` interface for OCR requests.
- Send the rendered page image as multimodal input accepted by the compatible provider.
- Use a strict OCR prompt that asks for transcription only, with no summarization, no normalization, and no inferred fill-in text.

## Failure and Fallback Rules

The OCR enhancement must not make Stage 2 brittle.

- Missing OCR configuration must not fail the batch.
- When settings are missing, suspicious pages fall back to native extraction and record `skipped_unconfigured`.
- OCR request failures must not fail the batch.
- When OCR fails, the pipeline falls back to native text when available and records `failed` or `fallback_native`.
- One failed page must not stop the rest of the source PDF.
- One failed source PDF must not stop the rest of the batch.

## Verification Requirements

Before this OCR enhancement is considered complete:

- `extract-page-text` automatically attempts OCR for suspicious pages without requiring a separate command.
- Every processed source has both `page-text/{source_id}.jsonl` and `ocr/{source_id}.jsonl`.
- Every page with `ocr_attempted=true` has a matching OCR audit row.
- Every page with OCR status `used` or `failed` records the model, base URL, and final text-source decision.
- Pages sent to OCR have matching rendered files under `ocr-renders/`.
- OCR-related unit tests cover success, skip, and failure paths.
- External API calls are mocked in tests rather than executed against the live provider.

## Implementation Handoff

The implementation plan for this document must cover:

- New OCR-specific models or schema extensions
- Stage 2 page-text pipeline updates
- OCR page rendering support
- OpenAI-compatible SDK wiring
- Deterministic text-selection logic
- OCR audit writing
- OCR-related tests
- Runbook updates for the new default behavior
