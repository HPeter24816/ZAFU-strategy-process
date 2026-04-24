# PDF Markdown Vision Extraction Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `uv run zafu-orch build-pdf-md` to convert each source PDF into a page-organized Markdown package using pure OpenAI-compatible vision recognition, full-page screenshots, and model-directed key visual crops.

**Architecture:** Add a focused `pdf_md.py` orchestration module that owns rendering, vision calls, crop generation, JSONL/audit writing, and Markdown assembly. Reuse existing path constants, source-index loading style, Pydantic model patterns, and OpenAI-compatible environment variables, but do not depend on native text extraction. Tests mock model calls and use generated images/PDFs so no live provider is called.

**Tech Stack:** Python 3.12, Pydantic v2, PyMuPDF (`fitz`), Pillow, OpenAI Python SDK, pytest, `uv`.

---

## File Structure

- Modify `src/zafu_content_orchestration/paths.py`: add the `pdf_md` temporary directory entry.
- Modify `src/zafu_content_orchestration/models.py`: add Pydantic contracts for page records, visual decisions, crop records, and audit records.
- Create `src/zafu_content_orchestration/pdf_md.py`: implement settings, package paths, rendering, model wrapper, response parsing, crop generation, Markdown assembly, per-source processing, and batch processing.
- Modify `src/zafu_content_orchestration/cli.py`: register `build-pdf-md` and route CLI arguments into `pdf_md.py`.
- Create `tests/test_pdf_md.py`: cover contracts and deterministic local behavior with mocked vision calls.

---

### Task 1: Models And Paths

**Files:**
- Modify: `src/zafu_content_orchestration/models.py`
- Modify: `src/zafu_content_orchestration/paths.py`
- Create: `src/zafu_content_orchestration/pdf_md.py`
- Create: `tests/test_pdf_md.py`

- [ ] **Step 1: Write failing tests for model contracts and output paths**

Create `tests/test_pdf_md.py`:

```python
from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from zafu_content_orchestration.models import (
    PDFMarkdownAudit,
    PDFMarkdownCropRecord,
    PDFMarkdownPageRecord,
    PDFMarkdownVisual,
)
from zafu_content_orchestration.paths import build_tmp_subdirs
from zafu_content_orchestration.pdf_md import build_pdf_md_package_paths


def test_build_tmp_subdirs_includes_pdf_md():
    subdirs = build_tmp_subdirs()

    assert "pdf_md" in subdirs
    assert subdirs["pdf_md"].as_posix().endswith(".tmp-analysis/zafu-content-orchestration/pdf-md")


def test_build_pdf_md_package_paths_uses_source_id(tmp_path):
    paths = build_pdf_md_package_paths("SRC-001", tmp_path)

    assert paths.root == tmp_path / "pdf-md" / "SRC-001"
    assert paths.assets == tmp_path / "pdf-md" / "SRC-001" / "assets"
    assert paths.index_md == tmp_path / "pdf-md" / "SRC-001" / "index.md"
    assert paths.pages_jsonl == tmp_path / "pdf-md" / "SRC-001" / "pages.jsonl"
    assert paths.crops_jsonl == tmp_path / "pdf-md" / "SRC-001" / "crops.jsonl"
    assert paths.audit_json == tmp_path / "pdf-md" / "SRC-001" / "audit.json"


def test_pdf_markdown_page_record_accepts_chinese_markdown():
    record = PDFMarkdownPageRecord(
        source_id="SRC-001",
        source_file="校园指南.pdf",
        page_number=1,
        page_image="assets/page-001.png",
        detected_title="校园服务",
        clean_markdown="## 校园服务\n\n请使用统一身份认证登录。",
        important_visuals=[
            PDFMarkdownVisual(
                visual_type="qr_code",
                reason="二维码提供办事入口",
                caption="办事入口二维码",
                crop_box={"x": 10, "y": 20, "width": 100, "height": 120},
                confidence="high",
            )
        ],
        warnings=[],
        model="vision-model",
        base_url="https://example.test/v1",
        status="ok",
        error=None,
    )

    dumped = json.dumps(record.model_dump(), ensure_ascii=False)

    assert "校园服务" in dumped
    assert record.important_visuals[0].crop_box["width"] == 100


def test_pdf_markdown_page_record_rejects_zero_page_number():
    with pytest.raises(ValidationError):
        PDFMarkdownPageRecord(
            source_id="SRC-001",
            source_file="sample.pdf",
            page_number=0,
            page_image="assets/page-000.png",
            detected_title=None,
            clean_markdown="text",
            important_visuals=[],
            warnings=[],
            model="vision-model",
            base_url="https://example.test/v1",
            status="ok",
            error=None,
        )


def test_pdf_markdown_audit_excludes_secrets():
    audit = PDFMarkdownAudit(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_count=2,
        render_dpi=220,
        model="vision-model",
        base_url="https://example.test/v1",
        started_at="2026-04-24T10:00:00+08:00",
        finished_at="2026-04-24T10:01:00+08:00",
        successful_pages=2,
        failed_pages=[],
        crop_count=1,
        warnings=[],
    )

    dumped = json.dumps(audit.model_dump(), ensure_ascii=False)

    assert "api_key" not in dumped.lower()
    assert "secret" not in dumped.lower()


def test_pdf_markdown_crop_record_uses_relative_asset_paths():
    record = PDFMarkdownCropRecord(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=1,
        page_image="assets/page-001.png",
        crop_image="assets/page-001-crop-001.png",
        visual_type="map",
        reason="地图说明校区位置",
        caption="校区地图",
        crop_box=[0, 0, 100, 100],
        confidence="medium",
    )

    assert record.crop_image == "assets/page-001-crop-001.png"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_pdf_md.py -q`

Expected: FAIL because the new models and package path helper are not defined.

- [ ] **Step 3: Add model contracts**

Append to `src/zafu_content_orchestration/models.py`:

```python
class PDFMarkdownVisual(BaseModel):
    visual_type: Literal[
        "photo",
        "table",
        "chart",
        "map",
        "qr_code",
        "screenshot",
        "flowchart",
        "form",
        "other",
    ]
    reason: str
    caption: str
    crop_box: dict[str, int]
    confidence: Literal["high", "medium", "low"]


class PDFMarkdownPageRecord(BaseModel):
    source_id: str
    source_file: str
    page_number: int = Field(gt=0)
    page_image: str
    detected_title: str | None = None
    clean_markdown: str
    important_visuals: list[PDFMarkdownVisual] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    model: str
    base_url: str
    status: Literal["ok", "failed"]
    error: str | None = None


class PDFMarkdownCropRecord(BaseModel):
    source_id: str
    source_file: str
    page_number: int = Field(gt=0)
    page_image: str
    crop_image: str
    visual_type: Literal[
        "photo",
        "table",
        "chart",
        "map",
        "qr_code",
        "screenshot",
        "flowchart",
        "form",
        "other",
    ]
    reason: str
    caption: str
    crop_box: list[int] = Field(min_length=4, max_length=4)
    confidence: Literal["high", "medium", "low"]


class PDFMarkdownAudit(BaseModel):
    source_id: str
    source_file: str
    page_count: int = Field(ge=0)
    render_dpi: int = Field(gt=0)
    model: str
    base_url: str
    started_at: str
    finished_at: str
    successful_pages: int = Field(ge=0)
    failed_pages: list[int] = Field(default_factory=list)
    crop_count: int = Field(ge=0)
    warnings: list[str] = Field(default_factory=list)
```

- [ ] **Step 4: Add pdf-md path entry and package path helper**

Modify `src/zafu_content_orchestration/paths.py` so `build_tmp_subdirs()` includes:

```python
"pdf_md": TMP_ROOT / "pdf-md",
```

Create `src/zafu_content_orchestration/pdf_md.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PDFMarkdownPackagePaths:
    root: Path
    assets: Path
    index_md: Path
    pages_jsonl: Path
    crops_jsonl: Path
    audit_json: Path


def build_pdf_md_package_paths(source_id: str, tmp_root: Path) -> PDFMarkdownPackagePaths:
    root = tmp_root / "pdf-md" / source_id
    return PDFMarkdownPackagePaths(
        root=root,
        assets=root / "assets",
        index_md=root / "index.md",
        pages_jsonl=root / "pages.jsonl",
        crops_jsonl=root / "crops.jsonl",
        audit_json=root / "audit.json",
    )
```

- [ ] **Step 5: Run tests to verify Task 1 passes**

Run: `uv run pytest tests/test_pdf_md.py -q`

Expected: PASS.

- [ ] **Step 6: Commit Task 1**

Run:

```powershell
git add src/zafu_content_orchestration/models.py src/zafu_content_orchestration/paths.py src/zafu_content_orchestration/pdf_md.py tests/test_pdf_md.py
git commit -m "feat: add pdf markdown artifact contracts"
```

---

### Task 2: Rendering And Crop Utilities

**Files:**
- Modify: `src/zafu_content_orchestration/pdf_md.py`
- Modify: `tests/test_pdf_md.py`

- [ ] **Step 1: Add failing tests for page image paths and crop behavior**

Append to `tests/test_pdf_md.py`:

```python
from PIL import Image

from zafu_content_orchestration.pdf_md import (
    clamp_crop_box,
    crop_visuals_for_page,
    page_image_rel_path,
    page_image_path,
)


def test_page_image_paths_are_zero_padded(tmp_path):
    paths = build_pdf_md_package_paths("SRC-001", tmp_path)

    assert page_image_rel_path(7) == "assets/page-007.png"
    assert page_image_path(paths, 7) == paths.assets / "page-007.png"


def test_clamp_crop_box_keeps_box_inside_image_bounds():
    assert clamp_crop_box(
        {"x": -10, "y": 20, "width": 250, "height": 300},
        image_width=200,
        image_height=180,
        margin=5,
    ) == [0, 15, 200, 180]


def test_clamp_crop_box_rejects_tiny_or_invalid_boxes():
    assert clamp_crop_box({"x": 1, "y": 1, "width": 0, "height": 10}, 100, 100) is None
    assert clamp_crop_box({"x": 1, "y": 1, "width": 3, "height": 3}, 100, 100) is None
    assert clamp_crop_box({"x": 200, "y": 200, "width": 10, "height": 10}, 100, 100) is None


def test_crop_visuals_for_page_writes_valid_crops(tmp_path):
    paths = build_pdf_md_package_paths("SRC-001", tmp_path)
    paths.assets.mkdir(parents=True)
    page_path = paths.assets / "page-001.png"
    Image.new("RGB", (200, 160), color="white").save(page_path)
    visual = PDFMarkdownVisual(
        visual_type="map",
        reason="地图说明位置",
        caption="校区地图",
        crop_box={"x": 10, "y": 20, "width": 80, "height": 60},
        confidence="high",
    )

    records, warnings = crop_visuals_for_page(
        package_paths=paths,
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=1,
        page_image_rel="assets/page-001.png",
        visuals=[visual],
    )

    assert warnings == []
    assert len(records) == 1
    assert records[0].crop_image == "assets/page-001-crop-001.png"
    assert (paths.assets / "page-001-crop-001.png").exists()


def test_crop_visuals_for_page_skips_invalid_crops(tmp_path):
    paths = build_pdf_md_package_paths("SRC-001", tmp_path)
    paths.assets.mkdir(parents=True)
    Image.new("RGB", (200, 160), color="white").save(paths.assets / "page-001.png")
    visual = PDFMarkdownVisual(
        visual_type="table",
        reason="invalid test",
        caption="invalid",
        crop_box={"x": 1, "y": 1, "width": 2, "height": 2},
        confidence="low",
    )

    records, warnings = crop_visuals_for_page(
        package_paths=paths,
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=1,
        page_image_rel="assets/page-001.png",
        visuals=[visual],
    )

    assert records == []
    assert warnings == ["page 1 visual 1 has invalid crop box"]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_pdf_md.py -q`

Expected: FAIL because the crop and page image helpers are not defined.

- [ ] **Step 3: Implement page image and crop helpers**

Add to `src/zafu_content_orchestration/pdf_md.py`:

```python
from PIL import Image

from zafu_content_orchestration.models import PDFMarkdownCropRecord, PDFMarkdownVisual


def page_image_rel_path(page_number: int) -> str:
    return f"assets/page-{page_number:03d}.png"


def page_image_path(package_paths: PDFMarkdownPackagePaths, page_number: int) -> Path:
    return package_paths.assets / f"page-{page_number:03d}.png"


def crop_image_rel_path(page_number: int, crop_index: int) -> str:
    return f"assets/page-{page_number:03d}-crop-{crop_index:03d}.png"


def clamp_crop_box(
    crop_box: dict[str, int],
    image_width: int,
    image_height: int,
    margin: int = 8,
    min_size: int = 8,
) -> list[int] | None:
    x = int(crop_box.get("x", 0))
    y = int(crop_box.get("y", 0))
    width = int(crop_box.get("width", 0))
    height = int(crop_box.get("height", 0))
    if width < min_size or height < min_size:
        return None
    left = max(0, x - margin)
    top = max(0, y - margin)
    right = min(image_width, x + width + margin)
    bottom = min(image_height, y + height + margin)
    if right - left < min_size or bottom - top < min_size:
        return None
    return [left, top, right, bottom]


def crop_visuals_for_page(
    package_paths: PDFMarkdownPackagePaths,
    source_id: str,
    source_file: str,
    page_number: int,
    page_image_rel: str,
    visuals: list[PDFMarkdownVisual],
) -> tuple[list[PDFMarkdownCropRecord], list[str]]:
    page_path = package_paths.root / page_image_rel
    records: list[PDFMarkdownCropRecord] = []
    warnings: list[str] = []
    with Image.open(page_path) as image:
        for visual_index, visual in enumerate(visuals, start=1):
            clamped = clamp_crop_box(visual.crop_box, image.width, image.height)
            if clamped is None:
                warnings.append(f"page {page_number} visual {visual_index} has invalid crop box")
                continue
            crop_rel = crop_image_rel_path(page_number, len(records) + 1)
            crop_path = package_paths.root / crop_rel
            image.crop(tuple(clamped)).save(crop_path)
            records.append(
                PDFMarkdownCropRecord(
                    source_id=source_id,
                    source_file=source_file,
                    page_number=page_number,
                    page_image=page_image_rel,
                    crop_image=crop_rel,
                    visual_type=visual.visual_type,
                    reason=visual.reason,
                    caption=visual.caption,
                    crop_box=clamped,
                    confidence=visual.confidence,
                )
            )
    return records, warnings


def render_pdf_page(pdf_path: Path, page_number: int, output_path: Path, dpi: int) -> None:
    import fitz

    output_path.parent.mkdir(parents=True, exist_ok=True)
    zoom = dpi / 72
    matrix = fitz.Matrix(zoom, zoom)
    with fitz.open(pdf_path) as document:
        page = document.load_page(page_number - 1)
        pixmap = page.get_pixmap(matrix=matrix, alpha=False)
        pixmap.save(output_path)
```

- [ ] **Step 4: Run tests to verify Task 2 passes**

Run: `uv run pytest tests/test_pdf_md.py -q`

Expected: PASS.

- [ ] **Step 5: Commit Task 2**

Run:

```powershell
git add src/zafu_content_orchestration/pdf_md.py tests/test_pdf_md.py
git commit -m "feat: add pdf markdown rendering crop utilities"
```

---

### Task 3: Vision Client And JSONL Writers

**Files:**
- Modify: `src/zafu_content_orchestration/pdf_md.py`
- Modify: `tests/test_pdf_md.py`

- [ ] **Step 1: Add failing tests for required config, payload, and JSONL writing**

Append to `tests/test_pdf_md.py`:

```python
from types import SimpleNamespace

from zafu_content_orchestration.pdf_md import (
    OpenAICompatiblePageVision,
    PDFMarkdownSettings,
    load_pdf_markdown_settings,
    write_jsonl_records,
)


class FakeVisionCompletions:
    def __init__(self, content: str) -> None:
        self.content = content
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self.content))]
        )


def test_load_pdf_markdown_settings_requires_all_env(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("OPENAI_MODEL", "vision-model")

    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        load_pdf_markdown_settings()


def test_load_pdf_markdown_settings_reads_env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("OPENAI_MODEL", "vision-model")

    assert load_pdf_markdown_settings() == PDFMarkdownSettings(
        api_key="secret",
        base_url="https://example.test/v1",
        model="vision-model",
    )


def test_analyze_page_uses_openai_compatible_vision_payload(tmp_path):
    image_path = tmp_path / "page.png"
    image_path.write_bytes(b"png-bytes")
    response_json = """
    {
      "page_number": 1,
      "detected_title": "校园服务",
      "clean_markdown": "## 校园服务\n\n正文",
      "important_visuals": [],
      "warnings": []
    }
    """
    completions = FakeVisionCompletions(response_json)
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    engine = OpenAICompatiblePageVision(
        PDFMarkdownSettings(
            api_key="secret",
            base_url="https://example.test/v1",
            model="vision-model",
        ),
        client=client,
    )

    record = engine.analyze_page(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=1,
        page_image_rel="assets/page-001.png",
        image_path=image_path,
    )

    assert record.clean_markdown.startswith("## 校园服务")
    assert record.model == "vision-model"
    payload = completions.calls[0]
    assert payload["model"] == "vision-model"
    assert payload["temperature"] == 0
    assert payload["messages"][0]["role"] == "user"
    assert payload["messages"][0]["content"][0]["type"] == "text"
    assert "structured JSON" in payload["messages"][0]["content"][0]["text"]
    assert payload["messages"][0]["content"][1]["type"] == "image_url"
    assert payload["messages"][0]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")


def test_write_jsonl_records_keeps_chinese_readable(tmp_path):
    path = tmp_path / "pages.jsonl"
    record = PDFMarkdownPageRecord(
        source_id="SRC-001",
        source_file="校园指南.pdf",
        page_number=1,
        page_image="assets/page-001.png",
        detected_title=None,
        clean_markdown="中文内容",
        important_visuals=[],
        warnings=[],
        model="vision-model",
        base_url="https://example.test/v1",
        status="ok",
        error=None,
    )

    write_jsonl_records(path, [record])

    assert path.read_text(encoding="utf-8") == json.dumps(record.model_dump(), ensure_ascii=False) + "\n"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_pdf_md.py -q`

Expected: FAIL because settings, vision client, and JSONL writer are not defined.

- [ ] **Step 3: Implement settings, parsing, vision client, and JSONL writer**

Add to `src/zafu_content_orchestration/pdf_md.py`:

```python
import base64
import json
import os
from typing import Any

from zafu_content_orchestration.models import PDFMarkdownPageRecord


@dataclass(frozen=True)
class PDFMarkdownSettings:
    api_key: str
    base_url: str
    model: str


def load_pdf_markdown_settings() -> PDFMarkdownSettings:
    missing = [name for name in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL") if not os.getenv(name)]
    if missing:
        raise RuntimeError("build-pdf-md requires OpenAI-compatible vision settings: " + ", ".join(missing))
    return PDFMarkdownSettings(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url=os.environ["OPENAI_BASE_URL"],
        model=os.environ["OPENAI_MODEL"],
    )


def _image_data_url(image_path: Path) -> str:
    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def _parse_json_object(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return json.loads(text)


class OpenAICompatiblePageVision:
    def __init__(self, settings: PDFMarkdownSettings, client: object | None = None) -> None:
        self.settings = settings
        if client is None:
            from openai import OpenAI

            client = OpenAI(api_key=settings.api_key, base_url=settings.base_url)
        self.client = client

    def analyze_page(
        self,
        source_id: str,
        source_file: str,
        page_number: int,
        page_image_rel: str,
        image_path: Path,
    ) -> PDFMarkdownPageRecord:
        prompt = (
            "You are preparing a Chinese university PDF page for Markdown processing. "
            "Read the provided rendered page image directly. Return structured JSON only. "
            "Clean OCR noise, broken line wraps, headings, lists, and visible tables into readable Markdown. "
            "Do not invent facts. If content is unreadable, add a warning. "
            "Return keys: page_number, detected_title, clean_markdown, important_visuals, warnings. "
            "Each important_visual must include visual_type, reason, caption, crop_box {x,y,width,height}, and confidence. "
            f"Source ID: {source_id}. Source file: {source_file}. Page number: {page_number}."
        )
        response = self.client.chat.completions.create(
            model=self.settings.model,
            temperature=0,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": _image_data_url(image_path)}},
                    ],
                }
            ],
        )
        data = _parse_json_object(response.choices[0].message.content)
        return PDFMarkdownPageRecord(
            source_id=source_id,
            source_file=source_file,
            page_number=page_number,
            page_image=page_image_rel,
            detected_title=data.get("detected_title"),
            clean_markdown=data.get("clean_markdown", ""),
            important_visuals=data.get("important_visuals", []),
            warnings=data.get("warnings", []),
            model=self.settings.model,
            base_url=self.settings.base_url,
            status="ok",
            error=None,
        )


def write_jsonl_records(path: Path, records: list[object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        for record in records:
            payload = record.model_dump() if hasattr(record, "model_dump") else record
            file.write(json.dumps(payload, ensure_ascii=False) + "\n")
```

- [ ] **Step 4: Run tests to verify Task 3 passes**

Run: `uv run pytest tests/test_pdf_md.py -q`

Expected: PASS.

- [ ] **Step 5: Commit Task 3**

Run:

```powershell
git add src/zafu_content_orchestration/pdf_md.py tests/test_pdf_md.py
git commit -m "feat: add pdf markdown vision client"
```

---

### Task 4: Markdown Assembly

**Files:**
- Modify: `src/zafu_content_orchestration/pdf_md.py`
- Modify: `tests/test_pdf_md.py`

- [ ] **Step 1: Add failing tests for page-organized Markdown**

Append to `tests/test_pdf_md.py`:

```python
from zafu_content_orchestration.pdf_md import build_index_markdown


def test_build_index_markdown_groups_content_by_page():
    page = PDFMarkdownPageRecord(
        source_id="SRC-001",
        source_file="校园指南.pdf",
        page_number=1,
        page_image="assets/page-001.png",
        detected_title="校园服务",
        clean_markdown="## 校园服务\n\n请登录办事大厅。",
        important_visuals=[],
        warnings=[],
        model="vision-model",
        base_url="https://example.test/v1",
        status="ok",
        error=None,
    )
    crop = PDFMarkdownCropRecord(
        source_id="SRC-001",
        source_file="校园指南.pdf",
        page_number=1,
        page_image="assets/page-001.png",
        crop_image="assets/page-001-crop-001.png",
        visual_type="qr_code",
        reason="入口二维码",
        caption="办事入口二维码",
        crop_box=[0, 0, 100, 100],
        confidence="high",
    )

    markdown = build_index_markdown(
        source_id="SRC-001",
        source_file="校园指南.pdf",
        pages=[page],
        crops=[crop],
    )

    assert markdown.startswith("# 校园指南\n")
    assert "Source ID: `SRC-001`" in markdown
    assert "## 第 1 页" in markdown
    assert "请登录办事大厅。" in markdown
    assert "![办事入口二维码](assets/page-001-crop-001.png)" in markdown


def test_build_index_markdown_marks_failed_pages():
    page = PDFMarkdownPageRecord(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=2,
        page_image="assets/page-002.png",
        detected_title=None,
        clean_markdown="",
        important_visuals=[],
        warnings=[],
        model="vision-model",
        base_url="https://example.test/v1",
        status="failed",
        error="provider timeout",
    )

    markdown = build_index_markdown(
        source_id="SRC-001",
        source_file="sample.pdf",
        pages=[page],
        crops=[],
    )

    assert "## 第 2 页" in markdown
    assert "本页视觉识别失败" in markdown
    assert "provider timeout" not in markdown
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_pdf_md.py -q`

Expected: FAIL because `build_index_markdown` is not defined.

- [ ] **Step 3: Implement Markdown assembly**

Add to `src/zafu_content_orchestration/pdf_md.py`:

```python
def _title_from_source_file(source_file: str) -> str:
    return Path(source_file).stem or source_file


def build_index_markdown(
    source_id: str,
    source_file: str,
    pages: list[PDFMarkdownPageRecord],
    crops: list[PDFMarkdownCropRecord],
) -> str:
    crops_by_page: dict[int, list[PDFMarkdownCropRecord]] = {}
    for crop in crops:
        crops_by_page.setdefault(crop.page_number, []).append(crop)

    lines = [
        f"# {_title_from_source_file(source_file)}",
        "",
        f"> Source ID: `{source_id}`",
        f"> Source file: `{source_file}`",
        "",
    ]
    for page in sorted(pages, key=lambda item: item.page_number):
        lines.extend([f"## 第 {page.page_number} 页", ""])
        if page.status == "failed":
            lines.extend(["> 本页视觉识别失败，请查看 `audit.json` 和 `pages.jsonl`。", ""])
            continue
        content = page.clean_markdown.strip()
        if content:
            lines.extend([content, ""])
        for crop in crops_by_page.get(page.page_number, []):
            lines.extend([f"![{crop.caption}]({crop.crop_image})", ""])
    return "\n".join(lines).rstrip() + "\n"
```

- [ ] **Step 4: Run tests to verify Task 4 passes**

Run: `uv run pytest tests/test_pdf_md.py -q`

Expected: PASS.

- [ ] **Step 5: Commit Task 4**

Run:

```powershell
git add src/zafu_content_orchestration/pdf_md.py tests/test_pdf_md.py
git commit -m "feat: assemble pdf markdown packages"
```

---

### Task 5: Per-Source Orchestration

**Files:**
- Modify: `src/zafu_content_orchestration/pdf_md.py`
- Modify: `tests/test_pdf_md.py`

- [ ] **Step 1: Add failing integration-style test with mocked vision engine**

Append to `tests/test_pdf_md.py`:

```python
from pathlib import Path

from zafu_content_orchestration.models import SourceIndexRecord
from zafu_content_orchestration.pdf_md import build_pdf_markdown_for_source


class FakePageVision:
    settings = PDFMarkdownSettings(
        api_key="secret",
        base_url="https://example.test/v1",
        model="vision-model",
    )

    def analyze_page(self, source_id, source_file, page_number, page_image_rel, image_path):
        return PDFMarkdownPageRecord(
            source_id=source_id,
            source_file=source_file,
            page_number=page_number,
            page_image=page_image_rel,
            detected_title=f"第{page_number}页标题",
            clean_markdown=f"第 {page_number} 页内容",
            important_visuals=[
                PDFMarkdownVisual(
                    visual_type="other",
                    reason="测试裁剪",
                    caption=f"第 {page_number} 页截图",
                    crop_box={"x": 0, "y": 0, "width": 50, "height": 50},
                    confidence="high",
                )
            ],
            warnings=[],
            model="vision-model",
            base_url="https://example.test/v1",
            status="ok",
            error=None,
        )


def _write_one_page_pdf(path: Path) -> None:
    import fitz

    document = fitz.open()
    page = document.new_page(width=200, height=200)
    page.insert_text((40, 80), "hello pdf")
    document.save(path)
    document.close()


def test_build_pdf_markdown_for_source_writes_package(tmp_path):
    pdf_dir = tmp_path / "docs" / "源材料"
    pdf_dir.mkdir(parents=True)
    pdf_path = pdf_dir / "sample.pdf"
    _write_one_page_pdf(pdf_path)
    source = SourceIndexRecord(
        source_id="SRC-001",
        file_name="sample.pdf",
        relative_path="docs/源材料/sample.pdf",
        sha256="abc",
        page_count=1,
        duplicate_status="canonical",
        canonical_source_id="SRC-001",
        likely_topics=[],
        contains_new_student_only_content=False,
        image_heavy_pages=[],
        text_status_summary="unknown",
    )

    audit = build_pdf_markdown_for_source(
        source=source,
        project_root=tmp_path,
        tmp_root=tmp_path / ".tmp-analysis" / "zafu-content-orchestration",
        vision_engine=FakePageVision(),
        dpi=72,
        force=True,
    )

    package_root = tmp_path / ".tmp-analysis" / "zafu-content-orchestration" / "pdf-md" / "SRC-001"
    assert audit.successful_pages == 1
    assert (package_root / "index.md").exists()
    assert (package_root / "pages.jsonl").exists()
    assert (package_root / "crops.jsonl").exists()
    assert (package_root / "audit.json").exists()
    assert (package_root / "assets" / "page-001.png").exists()
    assert (package_root / "assets" / "page-001-crop-001.png").exists()
    assert "第 1 页内容" in (package_root / "index.md").read_text(encoding="utf-8")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_pdf_md.py -q`

Expected: FAIL because `build_pdf_markdown_for_source` is not defined.

- [ ] **Step 3: Implement per-source orchestration**

Add to `src/zafu_content_orchestration/pdf_md.py`:

```python
from datetime import datetime, timezone

from zafu_content_orchestration.models import PDFMarkdownAudit, SourceIndexRecord


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _source_pdf_path(source: SourceIndexRecord, project_root: Path) -> Path:
    return project_root / source.relative_path


def build_pdf_markdown_for_source(
    source: SourceIndexRecord,
    project_root: Path,
    tmp_root: Path,
    vision_engine: OpenAICompatiblePageVision,
    dpi: int = 220,
    force: bool = False,
    max_pages: int | None = None,
) -> PDFMarkdownAudit:
    package_paths = build_pdf_md_package_paths(source.source_id, tmp_root)
    if (
        not force
        and package_paths.index_md.exists()
        and package_paths.pages_jsonl.exists()
        and package_paths.audit_json.exists()
    ):
        return PDFMarkdownAudit(**json.loads(package_paths.audit_json.read_text(encoding="utf-8")))

    package_paths.assets.mkdir(parents=True, exist_ok=True)
    started_at = _now_iso()
    pages: list[PDFMarkdownPageRecord] = []
    crops: list[PDFMarkdownCropRecord] = []
    warnings: list[str] = []
    failed_pages: list[int] = []
    page_total = source.page_count if max_pages is None else min(source.page_count, max_pages)
    pdf_path = _source_pdf_path(source, project_root)

    for page_number in range(1, page_total + 1):
        page_rel = page_image_rel_path(page_number)
        rendered_path = page_image_path(package_paths, page_number)
        try:
            if force or not rendered_path.exists():
                render_pdf_page(pdf_path, page_number, rendered_path, dpi)
            page_record = vision_engine.analyze_page(
                source_id=source.source_id,
                source_file=source.file_name,
                page_number=page_number,
                page_image_rel=page_rel,
                image_path=rendered_path,
            )
            page_crops, crop_warnings = crop_visuals_for_page(
                package_paths=package_paths,
                source_id=source.source_id,
                source_file=source.file_name,
                page_number=page_number,
                page_image_rel=page_rel,
                visuals=page_record.important_visuals,
            )
            warnings.extend(crop_warnings)
            pages.append(page_record)
            crops.extend(page_crops)
        except Exception as exc:
            failed_pages.append(page_number)
            pages.append(
                PDFMarkdownPageRecord(
                    source_id=source.source_id,
                    source_file=source.file_name,
                    page_number=page_number,
                    page_image=page_rel,
                    detected_title=None,
                    clean_markdown="",
                    important_visuals=[],
                    warnings=[],
                    model=vision_engine.settings.model,
                    base_url=vision_engine.settings.base_url,
                    status="failed",
                    error=str(exc),
                )
            )

    write_jsonl_records(package_paths.pages_jsonl, pages)
    write_jsonl_records(package_paths.crops_jsonl, crops)
    package_paths.index_md.write_text(
        build_index_markdown(source.source_id, source.file_name, pages, crops),
        encoding="utf-8",
    )
    audit = PDFMarkdownAudit(
        source_id=source.source_id,
        source_file=source.file_name,
        page_count=page_total,
        render_dpi=dpi,
        model=vision_engine.settings.model,
        base_url=vision_engine.settings.base_url,
        started_at=started_at,
        finished_at=_now_iso(),
        successful_pages=page_total - len(failed_pages),
        failed_pages=failed_pages,
        crop_count=len(crops),
        warnings=warnings,
    )
    package_paths.audit_json.write_text(
        json.dumps(audit.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return audit
```

- [ ] **Step 4: Run tests to verify Task 5 passes**

Run: `uv run pytest tests/test_pdf_md.py -q`

Expected: PASS.

- [ ] **Step 5: Commit Task 5**

Run:

```powershell
git add src/zafu_content_orchestration/pdf_md.py tests/test_pdf_md.py
git commit -m "feat: build per-source pdf markdown packages"
```

---

### Task 6: Batch CLI Command

**Files:**
- Modify: `src/zafu_content_orchestration/pdf_md.py`
- Modify: `src/zafu_content_orchestration/cli.py`
- Modify: `tests/test_pdf_md.py`

- [ ] **Step 1: Add failing tests for source filtering and missing index behavior**

Append to `tests/test_pdf_md.py`:

```python
from zafu_content_orchestration.pdf_md import filter_sources, load_source_index_for_pdf_md


def test_load_source_index_for_pdf_md_requires_existing_index(tmp_path):
    with pytest.raises(FileNotFoundError, match="build-source-index"):
        load_source_index_for_pdf_md(tmp_path)


def test_filter_sources_selects_requested_source_id():
    sources = [
        SourceIndexRecord(
            source_id="SRC-001",
            file_name="a.pdf",
            relative_path="docs/源材料/a.pdf",
            sha256="a",
            page_count=1,
            duplicate_status="canonical",
            canonical_source_id="SRC-001",
            likely_topics=[],
            contains_new_student_only_content=False,
            image_heavy_pages=[],
            text_status_summary="unknown",
        ),
        SourceIndexRecord(
            source_id="SRC-002",
            file_name="b.pdf",
            relative_path="docs/源材料/b.pdf",
            sha256="b",
            page_count=1,
            duplicate_status="canonical",
            canonical_source_id="SRC-002",
            likely_topics=[],
            contains_new_student_only_content=False,
            image_heavy_pages=[],
            text_status_summary="unknown",
        ),
    ]

    assert [source.source_id for source in filter_sources(sources, "SRC-002")] == ["SRC-002"]


def test_filter_sources_raises_for_unknown_source_id():
    with pytest.raises(ValueError, match="SRC-999"):
        filter_sources([], "SRC-999")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_pdf_md.py -q`

Expected: FAIL because batch helpers are not defined.

- [ ] **Step 3: Implement source-index loading, filtering, and batch processing**

Add to `src/zafu_content_orchestration/pdf_md.py`:

```python
def load_source_index_for_pdf_md(tmp_root: Path) -> list[SourceIndexRecord]:
    path = tmp_root / "source-index.json"
    if not path.exists():
        raise FileNotFoundError(
            f"{path} does not exist; run `uv run zafu-orch build-source-index` first"
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    return [SourceIndexRecord(**row) for row in data]


def filter_sources(
    sources: list[SourceIndexRecord], source_id: str | None
) -> list[SourceIndexRecord]:
    if source_id is None:
        return sources
    selected = [source for source in sources if source.source_id == source_id]
    if not selected:
        raise ValueError(f"source_id not found in source index: {source_id}")
    return selected


def build_pdf_markdown_batch(
    project_root: Path,
    tmp_root: Path,
    source_id: str | None = None,
    force: bool = False,
    dpi: int = 220,
    max_pages: int | None = None,
) -> list[PDFMarkdownAudit]:
    settings = load_pdf_markdown_settings()
    engine = OpenAICompatiblePageVision(settings)
    sources = filter_sources(load_source_index_for_pdf_md(tmp_root), source_id)
    return [
        build_pdf_markdown_for_source(
            source=source,
            project_root=project_root,
            tmp_root=tmp_root,
            vision_engine=engine,
            dpi=dpi,
            force=force,
            max_pages=max_pages,
        )
        for source in sources
    ]
```

- [ ] **Step 4: Wire CLI parser and command**

Modify `src/zafu_content_orchestration/cli.py` imports:

```python
from zafu_content_orchestration.pdf_md import build_pdf_markdown_batch
```

Add parser setup:

```python
    pdf_md_parser = subparsers.add_parser("build-pdf-md")
    pdf_md_parser.add_argument("--source-id")
    pdf_md_parser.add_argument("--force", action="store_true")
    pdf_md_parser.add_argument("--dpi", type=int, default=220)
    pdf_md_parser.add_argument("--max-pages", type=int)
```

Add command branch:

```python
    elif args.command == "build-pdf-md":
        audits = build_pdf_markdown_batch(
            project_root=PROJECT_ROOT,
            tmp_root=TMP_ROOT,
            source_id=args.source_id,
            force=args.force,
            dpi=args.dpi,
            max_pages=args.max_pages,
        )
        successful_pages = sum(audit.successful_pages for audit in audits)
        failed_pages = sum(len(audit.failed_pages) for audit in audits)
        print(
            f"wrote {len(audits)} pdf-md packages "
            f"({successful_pages} successful pages, {failed_pages} failed pages)"
        )
```

- [ ] **Step 5: Run targeted tests**

Run: `uv run pytest tests/test_pdf_md.py -q`

Expected: PASS.

- [ ] **Step 6: Run existing relevant tests**

Run: `uv run pytest tests/test_paths.py tests/test_models.py tests/test_ocr.py tests/test_page_text.py tests/test_pdf_md.py -q`

Expected: PASS. If a pre-existing unrelated failure appears, record the failing test and continue only after confirming it is unrelated to changed files.

- [ ] **Step 7: Commit Task 6**

Run:

```powershell
git add src/zafu_content_orchestration/pdf_md.py src/zafu_content_orchestration/cli.py tests/test_pdf_md.py
git commit -m "feat: add build-pdf-md cli"
```

---

### Task 7: Final Verification And Smoke Run

**Files:**
- Modify changed source or test files only if verification exposes a defect in this feature.

- [ ] **Step 1: Run full unit test suite**

Run: `uv run pytest`

Expected: PASS.

- [ ] **Step 2: Verify command help includes `build-pdf-md`**

Run: `uv run zafu-orch --help`

Expected: output lists `build-pdf-md` among available commands.

- [ ] **Step 3: Run configuration failure smoke test without secrets**

Run:

```powershell
$oldKey=$env:OPENAI_API_KEY
Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue
uv run zafu-orch build-pdf-md --source-id SRC-NONEXISTENT
$env:OPENAI_API_KEY=$oldKey
```

Expected: command fails early with a clear message mentioning `OPENAI_API_KEY`. It must not print or persist any secret value.

- [ ] **Step 4: Run real smoke test when vision env is configured**

If `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `OPENAI_MODEL` are configured and `source-index.json` exists, choose one real source ID from `.tmp-analysis/zafu-content-orchestration/source-index.json` and run:

```powershell
uv run zafu-orch build-pdf-md --source-id <real-source-id> --max-pages 2 --force
```

Expected output:

```text
wrote 1 pdf-md packages (2 successful pages, 0 failed pages)
```

Verify these files exist:

```text
.tmp-analysis/zafu-content-orchestration/pdf-md/<real-source-id>/index.md
.tmp-analysis/zafu-content-orchestration/pdf-md/<real-source-id>/pages.jsonl
.tmp-analysis/zafu-content-orchestration/pdf-md/<real-source-id>/crops.jsonl
.tmp-analysis/zafu-content-orchestration/pdf-md/<real-source-id>/audit.json
.tmp-analysis/zafu-content-orchestration/pdf-md/<real-source-id>/assets/page-001.png
```

- [ ] **Step 5: Inspect generated artifacts for secret leakage**

If `$env:OPENAI_API_KEY` is non-empty, run:

```powershell
Select-String -Path .tmp-analysis\zafu-content-orchestration\pdf-md\*\*.json,.tmp-analysis\zafu-content-orchestration\pdf-md\*\*.jsonl,.tmp-analysis\zafu-content-orchestration\pdf-md\*\index.md -Pattern $env:OPENAI_API_KEY -SimpleMatch -ErrorAction SilentlyContinue
```

Expected: no matches.

Also run:

```powershell
Select-String -Path .tmp-analysis\zafu-content-orchestration\pdf-md\*\*.json,.tmp-analysis\zafu-content-orchestration\pdf-md\*\*.jsonl,.tmp-analysis\zafu-content-orchestration\pdf-md\*\index.md -Pattern "api_key" -SimpleMatch -ErrorAction SilentlyContinue
```

Expected: no matches.

- [ ] **Step 6: Commit verification fixes if needed**

If Task 7 required code fixes, commit only those changed files:

```powershell
git add <changed-files>
git commit -m "fix: stabilize pdf markdown extraction verification"
```

If no fixes were needed, do not create an empty commit.

---

## Self-Review Checklist

- Spec coverage: Tasks implement pure vision page recognition, per-PDF output packages, full-page screenshots, key crop generation, page-organized Markdown, JSONL/audit artifacts, required OpenAI-compatible env, page-scoped failures, and mocked tests.
- Placeholder scan: This plan contains no placeholder markers or vague future-work steps.
- Type consistency: The plan consistently uses `PDFMarkdownSettings`, `OpenAICompatiblePageVision`, `PDFMarkdownPageRecord`, `PDFMarkdownCropRecord`, `PDFMarkdownAudit`, and `build_pdf_markdown_for_source`.
- Scope control: The plan does not modify final website content generation and does not add native text extraction to this stage.
