# PDF Markdown Vision Extraction Design

Date: 2026-04-24
Status: Draft for user review

## Scope

This design adds a high-quality PDF-to-Markdown preparation stage for the ZAFU source corpus. It processes each PDF under `docs/源材料/` into an independent Markdown package that is easy for a human or later LLM workflow to inspect, copy, summarize, and reorganize.

This stage does not write final website pages under `src/content/strategy/zafu/**`. It creates intermediate, auditable per-PDF Markdown packages under `.tmp-analysis/zafu-content-orchestration/pdf-md/`.

The chosen approach is pure LLM vision recognition. Each PDF page is rendered as an image and sent to an OpenAI-compatible vision model. The model produces cleaned page-level Markdown and key visual-region decisions. Cost is not a primary constraint; quality, readability, and page traceability are the priorities.

## Goals

- Convert every source PDF into one independent `index.md` package.
- Organize each Markdown file by original page number.
- Use LLM vision recognition directly on rendered page images.
- Clean OCR noise, broken line wraps, heading hierarchy, lists, and tables into readable Markdown.
- Preserve page traceability for every text section and every cropped visual.
- Save a full-page screenshot for every page.
- Ask the vision model to identify important visual regions and crop them locally.
- Avoid persisting secrets, especially `OPENAI_API_KEY`.

## Non-Goals

- Do not generate final website topic pages in this stage.
- Do not classify PDFs into the final navigation tree in this stage.
- Do not merge facts across PDFs in this stage.
- Do not infer missing facts that are not visible on the rendered page.
- Do not require native PDF text extraction as an input to the model.

## Output Tree

The command writes one directory per source PDF:

```text
.tmp-analysis/zafu-content-orchestration/pdf-md/
  {source_id}/
    index.md
    audit.json
    pages.jsonl
    crops.jsonl
    assets/
      page-001.png
      page-001-crop-001.png
      page-001-crop-002.png
      page-002.png
```

`source_id` must come from the source index so outputs remain stable across reruns.

## Markdown Format

Each `index.md` is organized strictly by page:

```markdown
# {PDF title or file name}

> Source ID: `{source_id}`
> Source file: `{source_file}`

## 第 1 页

{cleaned Markdown for page 1}

![{caption}](assets/page-001-crop-001.png)

## 第 2 页

{cleaned Markdown for page 2}
```

The Markdown body uses the model's cleaned page text. It may normalize whitespace, repair broken line wraps, convert visible tables to Markdown tables, and promote obvious headings. It must not invent facts. If text is unreadable or ambiguous, the page section must include a short warning rather than a guessed reconstruction.

Full-page screenshots are saved in `assets/` for audit and review, but they are not inserted into `index.md` by default. Only model-selected cropped visuals are inserted into the page section.

## Page Rendering

Use PyMuPDF to render every page to PNG before calling the model.

Recommended defaults:

- DPI: `220`
- Color: RGB PNG
- File name: `assets/page-{page_number:03d}.png`
- Page number: one-based in every artifact

The renderer must create parent directories before writing files. Existing page images may be reused unless `--force` is passed.

## LLM Vision Contract

Each rendered page image is sent to the configured OpenAI-compatible vision model. The call must request structured JSON only.

Required input context:

- `source_id`
- `source_file`
- `page_number`
- rendered page image
- instruction that the output is for page-level Markdown preparation

Required JSON fields:

```json
{
  "page_number": 1,
  "detected_title": "string or null",
  "clean_markdown": "string",
  "important_visuals": [
    {
      "visual_type": "photo | table | chart | map | qr_code | screenshot | flowchart | form | other",
      "reason": "why this region is useful",
      "caption": "short Markdown image alt/caption text",
      "crop_box": {
        "x": 0,
        "y": 0,
        "width": 100,
        "height": 100
      },
      "confidence": "high | medium | low"
    }
  ],
  "warnings": ["string"]
}
```

Crop coordinates are pixel coordinates relative to the rendered PNG. The model must only return crop boxes for regions visible on the page. If no visual is useful, `important_visuals` must be an empty array.

## Crop Rules

Local code performs cropping after the model response is validated.

Rules:

- Clamp crop boxes to page image bounds.
- Reject zero-area or extremely small crop boxes.
- Add a small configurable margin around accepted crops when possible.
- Save crops as `assets/page-{page_number:03d}-crop-{index:03d}.png`.
- Record every accepted crop in `crops.jsonl`.
- If a crop box is invalid, skip the crop and record a warning in `audit.json` or the page record.

Important visual candidates include maps, QR codes, app or website screenshots, flowcharts, forms, key tables that should remain visually preserved, diagrams, photos with explanatory value, and any image the model identifies as important for later Markdown processing.

## Artifact Contracts

### `pages.jsonl`

One JSON object per PDF page:

```json
{
  "source_id": "string",
  "source_file": "string",
  "page_number": 1,
  "page_image": "assets/page-001.png",
  "detected_title": "string or null",
  "clean_markdown": "string",
  "important_visuals": [],
  "warnings": [],
  "model": "string",
  "base_url": "string",
  "status": "ok | failed",
  "error": "string or null"
}
```

Use `ensure_ascii=False` when writing JSONL so Chinese text stays readable.

### `crops.jsonl`

One JSON object per accepted crop:

```json
{
  "source_id": "string",
  "source_file": "string",
  "page_number": 1,
  "page_image": "assets/page-001.png",
  "crop_image": "assets/page-001-crop-001.png",
  "visual_type": "qr_code",
  "reason": "string",
  "caption": "string",
  "crop_box": [0, 0, 100, 100],
  "confidence": "high | medium | low"
}
```

### `audit.json`

One JSON object per PDF package:

```json
{
  "source_id": "string",
  "source_file": "string",
  "page_count": 1,
  "render_dpi": 220,
  "model": "string",
  "base_url": "string",
  "started_at": "ISO-8601 string",
  "finished_at": "ISO-8601 string",
  "successful_pages": 1,
  "failed_pages": [],
  "crop_count": 0,
  "warnings": []
}
```

`audit.json` may include the model name and base URL. It must never include `OPENAI_API_KEY` or other secret values.

## CLI Design

Add a command:

```powershell
uv run zafu-orch build-pdf-md
```

Useful options:

```powershell
uv run zafu-orch build-pdf-md --source-id <source_id>
uv run zafu-orch build-pdf-md --force
uv run zafu-orch build-pdf-md --dpi 220
uv run zafu-orch build-pdf-md --max-pages 5
```

Behavior:

- Without `--source-id`, process every source in `source-index.json`.
- If `source-index.json` is missing, instruct the user to run `uv run zafu-orch build-source-index` first.
- Without `--force`, skip a PDF package when `index.md`, `pages.jsonl`, and `audit.json` already exist and all pages succeeded.
- `--max-pages` is for smoke testing and does not change artifact contracts.

## Configuration

Use the existing OpenAI-compatible environment variables:

```powershell
$env:OPENAI_API_KEY="..."
$env:OPENAI_BASE_URL="https://..."
$env:OPENAI_MODEL="..."
```

Unlike optional OCR in the existing Stage 2 flow, this command requires a configured vision model. If any variable is missing, fail early with a clear message before processing PDFs.

## Failure Handling

Failure is page-scoped where possible.

- Retry transient model or network failures up to a small fixed count.
- If one page fails, continue processing later pages.
- Write a failed page record to `pages.jsonl`.
- Add the failed page number to `audit.json`.
- In `index.md`, include a visible note under that page heading:

```markdown
> 本页视觉识别失败，请查看 `audit.json` 和 `pages.jsonl`。
```

If rendering a PDF page fails, record the failure and continue when possible. If opening the PDF fails, mark the whole source package as failed in `audit.json`.

## Validation

Add targeted tests for deterministic local behavior:

- Output path construction for `pdf-md/{source_id}` packages.
- Page rendering file naming.
- Crop box clamping and invalid crop rejection.
- Markdown assembly from successful and failed page records.
- JSONL writing with `ensure_ascii=False`.
- Early configuration failure when required OpenAI variables are absent.

Tests must mock LLM calls and must not call a live provider.

Manual smoke test after implementation:

```powershell
uv run zafu-orch build-source-index
uv run zafu-orch build-pdf-md --source-id <one-source-id> --max-pages 2 --force
```

Full run after smoke success:

```powershell
uv run zafu-orch build-pdf-md --force
```

## Open Questions Resolved

- Output is one independent package per PDF.
- Markdown is organized by page number.
- The model produces cleaned Markdown rather than raw OCR text.
- Every page gets a full-page screenshot.
- The model selects key visual regions for local cropping.
- Full-page screenshots are audit assets and are not inserted into Markdown by default.
- The command uses pure LLM vision recognition rather than native text extraction.
