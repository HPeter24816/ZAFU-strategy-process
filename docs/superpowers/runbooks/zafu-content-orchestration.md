# ZAFU Content Orchestration Runbook

## Deterministic setup

1. `uv sync`
2. Optional OCR configuration for providers that expose an OpenAI-compatible vision model:
   `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `OPENAI_MODEL`
3. `uv run zafu-orch init-skeleton`
4. `uv run zafu-orch build-source-index`
5. `uv run zafu-orch extract-page-text`
6. `uv run zafu-orch verify-stage2`

`extract-page-text` always performs native PDF text extraction first. When a page is suspicious, it automatically attempts OCR if all three OCR environment variables are configured. Missing OCR configuration does not fail the batch; suspicious pages fall back to native text and record `skipped_unconfigured`.

Stage 2 writes:

- `.tmp-analysis/zafu-content-orchestration/page-text/{source_id}.jsonl`
- `.tmp-analysis/zafu-content-orchestration/ocr/{source_id}.jsonl`
- `.tmp-analysis/zafu-content-orchestration/ocr-renders/{source_id}-p{page}.png` only for pages sent to the OCR model

## Semantic worker stages

1. Dispatch extraction workers with `docs/superpowers/prompts/zafu-content/extraction-batch.md`
2. Validate every extraction JSONL file with `uv run zafu-orch validate-artifact --kind extraction --path <file>`
3. Dispatch image-review workers with `docs/superpowers/prompts/zafu-content/image-review-batch.md`
4. Validate every image decision JSONL file with `uv run zafu-orch validate-artifact --kind image-decision --path <file>`
5. Dispatch validation workers with `docs/superpowers/prompts/zafu-content/validation-batch.md`
6. Validate every validation JSONL file with `uv run zafu-orch validate-artifact --kind validation --path <file>`
7. Dispatch draft workers with `docs/superpowers/prompts/zafu-content/draft-assembly.md`
8. Validate every draft source-map file with `uv run zafu-orch validate-artifact --kind draft-sources --path <file>`

## Final write and audit

1. Main agent writes final Markdown under `src/content/strategy/zafu/**`
2. Main agent copies approved assets into `src/content/strategy/zafu/{section_slug}/{topic_slug}/assets/`
3. Main agent exports audit JSON with `uv run zafu-orch finalize --source-index .tmp-analysis/zafu-content-orchestration/source-index.json --duplicate-groups .tmp-analysis/zafu-content-orchestration/duplicate-groups.json --page-sources .tmp-analysis/zafu-content-orchestration/drafts/page-sources.json --source-coverage .tmp-analysis/zafu-content-orchestration/source-coverage.json --image-manifest .tmp-analysis/zafu-content-orchestration/image-decisions/image-manifest.json`
4. Main agent runs `uv run zafu-orch verify`
5. Main agent manually spot-checks `page-sources.json` rows that contain dates, numbers, contacts, or entry paths to confirm non-empty `validation_ids`
