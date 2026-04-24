# AGENTS.md

## Project Overview

This repository contains deterministic Python tooling for the ZAFU strategy content pipeline. The goal is to convert source PDFs about Zhejiang A&F University campus services, guides, notices, and student-life topics into structured intermediate artifacts and final Markdown content with auditable source coverage.

Primary package: `zafu_content_orchestration` under `src/`.

Runtime target: Python `>=3.12`, managed with `uv`.

CLI entry point: `uv run zafu-orch ...`.

## Repository Layout

- `src/zafu_content_orchestration/`: pipeline code, Pydantic contracts, OCR selection logic, path constants, verification helpers, and CLI wiring.
- `tests/`: pytest unit tests for models, OCR settings/calls, OCR selection, page text processing, paths, and verification.
- `docs/superpowers/runbooks/zafu-content-orchestration.md`: operational runbook for the content pipeline.
- `docs/superpowers/specs/`: design documents for orchestration and OCR preprocessing.
- `docs/superpowers/prompts/zafu-content/`: prompts for semantic extraction workers.
- `docs/源材料/`: source PDF corpus currently present in this worktree.
- `.tmp-analysis/zafu-content-orchestration/`: generated intermediate artifacts; do not treat as source of truth unless a task explicitly asks for generated outputs.

## Setup And Commands

Use `uv` for dependency management and command execution.

```powershell
uv sync
uv run pytest
uv run zafu-orch init-skeleton
uv run zafu-orch build-source-index
uv run zafu-orch extract-page-text
uv run zafu-orch verify-stage2
uv run zafu-orch verify
```

For targeted tests, use examples like:

```powershell
uv run pytest tests/test_ocr_selection.py
uv run pytest tests/test_page_text.py
```

## Pipeline Notes

The deterministic Stage 2 flow is documented in the runbook and currently consists of:

1. Initialize the content skeleton.
2. Build a source index and duplicate groups.
3. Extract native page text from PDFs.
4. Attempt OCR for suspicious pages when OCR settings are configured.
5. Verify page-text and OCR audit artifacts.

Stage 2 writes these key artifacts:

- `.tmp-analysis/zafu-content-orchestration/page-text/{source_id}.jsonl`
- `.tmp-analysis/zafu-content-orchestration/ocr/{source_id}.jsonl`
- `.tmp-analysis/zafu-content-orchestration/ocr-renders/{source_id}-p{page}.png` for pages actually sent to OCR

Final audit reports are expected under `docs/superpowers/reports/zafu-content/`.

## OCR Configuration

OCR is optional and must be OpenAI-compatible. Configure all three environment variables to enable live OCR:

```powershell
$env:OPENAI_API_KEY="..."
$env:OPENAI_BASE_URL="https://..."
$env:OPENAI_MODEL="..."
```

If any OCR variable is missing, suspicious pages must fall back to native extraction and record `skipped_unconfigured`; the batch should not fail because OCR is unavailable.

Never write `OPENAI_API_KEY` or secret values into generated artifacts, tests, logs, or documentation.

Tests must mock external OCR/API calls. Do not call a live provider from unit tests.

## Code Conventions

- Keep behavior deterministic where possible; generated artifacts should be reproducible from source PDFs and code.
- Prefer Pydantic models in `models.py` as artifact contracts. Update tests when adding or changing fields.
- Preserve JSONL contracts for intermediate worker artifacts. Each non-empty line should be one JSON object.
- Use `ensure_ascii=False` when writing Chinese content to JSON/JSONL.
- Keep OCR selection conservative. Do not infer missing page text; only choose between native, OCR, merged, or empty text based on explicit page content.
- Do not persist API keys. OCR audit records may include model/base URL but not secrets.
- Prefer small, focused functions with explicit path parameters in tests so temporary directories can be injected.

## Verification Expectations

Before claiming a code change is complete, run the most relevant tests. For broad changes, run:

```powershell
uv run pytest
```

For pipeline behavior changes, also run the relevant CLI verification command when the required artifacts exist:

```powershell
uv run zafu-orch verify-stage2
uv run zafu-orch verify
```

If a verification command cannot be run because generated artifacts or environment variables are absent, state that clearly in the final response.

## Current Implementation Cautions

- `src/zafu_content_orchestration/cli.py` imports modules such as `contracts`, `finalize`, `indexing`, `skeleton`, and `images`; confirm these files exist in the current branch before relying on full CLI execution.
- `src/zafu_content_orchestration/paths.py` currently sets `DOC_ROOT = PROJECT_ROOT / "doc"`, while this worktree contains source PDFs under `docs/源材料/`. Verify intended path behavior before changing source-index or extraction code.
- `rg` may be unavailable or blocked in this environment. If it fails, use PowerShell `Get-ChildItem` and `Select-String`.

## Content Quality Rules

When producing final Markdown content under `src/content/strategy/zafu/**`:

- Keep source traceability through `page-sources.json`, `source-coverage.json`, and image manifests.
- Avoid placeholders such as `TODO`, `TBD`, `待补充`, or `占位`; verification rejects them.
- Topic pages with three path parts under `src/content/strategy/zafu/` should contain 4 to 8 H2 headings.
- Manually spot-check rows containing dates, numbers, contacts, entry paths, or policy-sensitive facts.

## Git And Generated Files

- Do not revert user changes unless explicitly requested.
- Avoid committing generated `.tmp-analysis/` artifacts unless the task explicitly asks for them.
- Treat PDFs in `docs/源材料/` as input material; do not rename or delete them without explicit instruction.
