from __future__ import annotations

import base64
import json
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

import fitz
from openai import OpenAI
from pydantic import BaseModel
from PIL import Image

from zafu_content_orchestration.models import (
    PDFMarkdownAudit,
    PDFMarkdownCropRecord,
    PDFMarkdownPageRecord,
    PDFMarkdownVisual,
    SourceIndexRecord,
)


@dataclass(frozen=True)
class PDFMarkdownPackagePaths:
    root: Path
    assets: Path
    index_md: Path
    pages_jsonl: Path
    crops_jsonl: Path
    audit_json: Path


class PDFMarkdownSettings(BaseModel):
    api_key: str
    base_url: str
    model: str


class PageVisionEngine(Protocol):
    model: str
    base_url: str

    def recognize_page(self, image_path: Path) -> str: ...


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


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


def page_image_rel_path(page_number: int) -> str:
    return f"assets/page-{page_number:03d}.png"


def page_image_path(paths: PDFMarkdownPackagePaths, page_number: int) -> Path:
    return paths.root / page_image_rel_path(page_number)


def render_pdf_pages(
    pdf_path: Path,
    paths: PDFMarkdownPackagePaths,
    dpi: int = 220,
    max_pages: int | None = None,
) -> list[Path]:
    paths.assets.mkdir(parents=True, exist_ok=True)
    rendered: list[Path] = []
    document = fitz.open(pdf_path)
    try:
        page_total = len(document) if max_pages is None else min(len(document), max_pages)
        matrix = fitz.Matrix(dpi / 72, dpi / 72)
        for index in range(page_total):
            output_path = page_image_path(paths, index + 1)
            pixmap = document[index].get_pixmap(matrix=matrix, alpha=False)
            pixmap.save(output_path)
            rendered.append(output_path)
    finally:
        document.close()
    return rendered


def clamp_crop_box(
    crop_box: dict[str, int],
    image_width: int,
    image_height: int,
    margin: int = 0,
) -> list[int] | None:
    x = int(crop_box.get("x", 0))
    y = int(crop_box.get("y", 0))
    width = int(crop_box.get("width", 0))
    height = int(crop_box.get("height", 0))
    if width <= 0 or height <= 0:
        return None
    left = max(0, x - margin)
    top = max(0, y - margin)
    right = min(image_width, x + width + margin)
    bottom = min(image_height, y + height + margin)
    if right <= left or bottom <= top:
        return None
    if right - left < 5 or bottom - top < 5:
        return None
    return [left, top, right, bottom]


def crop_visuals_for_page(paths: PDFMarkdownPackagePaths, page: PDFMarkdownPageRecord) -> list[PDFMarkdownCropRecord]:
    source_image = paths.root / page.page_image
    if not source_image.exists():
        return []
    crops: list[PDFMarkdownCropRecord] = []
    with Image.open(source_image) as image:
        for visual in page.important_visuals:
            crop_box = clamp_crop_box(visual.crop_box, image.width, image.height, margin=0)
            if crop_box is None:
                continue
            crop_number = len(crops) + 1
            crop_rel_path = f"assets/page-{page.page_number:03d}-crop-{crop_number:02d}.png"
            crop_path = paths.root / crop_rel_path
            image.crop(tuple(crop_box)).save(crop_path)
            crops.append(
                PDFMarkdownCropRecord(
                    source_id=page.source_id,
                    source_file=page.source_file,
                    page_number=page.page_number,
                    page_image=page.page_image,
                    crop_image=crop_rel_path,
                    crop_box=crop_box,
                    visual_type=visual.visual_type,
                    caption=visual.caption,
                    reason=visual.reason,
                    confidence=visual.confidence,
                )
            )
    return crops


def load_pdf_markdown_settings() -> PDFMarkdownSettings:
    missing = [
        name
        for name in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL")
        if not os.getenv(name)
    ]
    if missing:
        raise RuntimeError(f"Missing required vision configuration: {', '.join(missing)}")
    return PDFMarkdownSettings(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url=os.environ["OPENAI_BASE_URL"],
        model=os.environ["OPENAI_MODEL"],
    )


def _extract_json_object(content: str) -> dict[str, Any]:
    stripped = content.strip()
    fence_match = re.search(r"```(?:json)?\s*(.*?)\s*```", stripped, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        stripped = fence_match.group(1).strip()
    return json.loads(stripped)


def parse_page_vision_response(
    source_id: str,
    source_file: str,
    page_number: int,
    page_image: str,
    model: str,
    base_url: str,
    content: str,
) -> PDFMarkdownPageRecord:
    payload = _extract_json_object(content)
    visuals = [PDFMarkdownVisual(**item) for item in payload.get("important_visuals", [])]
    return PDFMarkdownPageRecord(
        source_id=source_id,
        source_file=source_file,
        page_number=page_number,
        page_image=page_image,
        detected_title=payload.get("detected_title"),
        clean_markdown=payload.get("clean_markdown", ""),
        important_visuals=visuals,
        warnings=list(payload.get("warnings", [])),
        model=model,
        base_url=base_url,
        status="ok",
        error=None,
    )


def write_jsonl(path: Path, records: list[BaseModel]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record.model_dump(), ensure_ascii=False) + "\n")


class OpenAICompatiblePageVision:
    def __init__(self, settings: PDFMarkdownSettings) -> None:
        self.model = settings.model
        self.base_url = settings.base_url
        self._client = OpenAI(api_key=settings.api_key, base_url=settings.base_url)

    def recognize_page(self, image_path: Path) -> str:
        image_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": "Convert the PDF page image into clean page-scoped Markdown and identify important visuals as JSON only.",
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Return JSON with detected_title, clean_markdown, important_visuals, warnings. "
                                "Each important_visual needs visual_type, reason, caption, crop_box{x,y,width,height}, confidence."
                            ),
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{image_b64}"},
                        },
                    ],
                },
            ],
            temperature=0,
        )
        content = response.choices[0].message.content
        if content is None:
            raise RuntimeError("Vision response did not include message content")
        return content


def assemble_pdf_markdown(
    paths: PDFMarkdownPackagePaths,
    source_file: str,
    pages: list[PDFMarkdownPageRecord],
    crops: list[PDFMarkdownCropRecord],
) -> None:
    crops_by_page: dict[int, list[PDFMarkdownCropRecord]] = {}
    for crop in crops:
        crops_by_page.setdefault(crop.page_number, []).append(crop)

    lines = [f"# {source_file}", ""]
    for page in sorted(pages, key=lambda item: item.page_number):
        lines.extend([f"## Page {page.page_number}", "", f"![Page {page.page_number}]({page.page_image})", ""])
        if page.status == "failed":
            lines.extend([f"> Page recognition failed: {page.error or 'unknown error'}", ""])
            continue
        markdown = page.clean_markdown.strip()
        if markdown:
            lines.extend([markdown, ""])
        page_crops = crops_by_page.get(page.page_number, [])
        if page_crops:
            lines.extend(["### Key Visuals", ""])
            for crop in page_crops:
                alt_text = crop.caption or crop.visual_type
                lines.extend([f"![{alt_text}]({crop.crop_image})", "", f"- Type: {crop.visual_type}", f"- Reason: {crop.reason}", f"- Confidence: {crop.confidence}", ""])
    paths.root.mkdir(parents=True, exist_ok=True)
    paths.index_md.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def build_pdf_markdown_for_source(
    source: SourceIndexRecord,
    project_root: Path,
    tmp_root: Path,
    vision_engine: PageVisionEngine,
    dpi: int = 220,
    force: bool = False,
    max_pages: int | None = None,
) -> PDFMarkdownAudit:
    started_at = now_iso()
    paths = build_pdf_md_package_paths(source.source_id, tmp_root)
    if force and paths.root.exists():
        shutil.rmtree(paths.root)
    paths.assets.mkdir(parents=True, exist_ok=True)
    pdf_path = project_root / source.relative_path
    rendered = render_pdf_pages(pdf_path, paths, dpi=dpi, max_pages=max_pages)
    pages: list[PDFMarkdownPageRecord] = []
    crops: list[PDFMarkdownCropRecord] = []
    warnings: list[str] = []

    for image_path in rendered:
        page_number = int(image_path.stem.split("-")[-1])
        rel_path = page_image_rel_path(page_number)
        try:
            content = vision_engine.recognize_page(image_path)
            page_record = parse_page_vision_response(
                source_id=source.source_id,
                source_file=source.file_name,
                page_number=page_number,
                page_image=rel_path,
                model=vision_engine.model,
                base_url=vision_engine.base_url,
                content=content,
            )
        except Exception as exc:
            page_record = PDFMarkdownPageRecord(
                source_id=source.source_id,
                source_file=source.file_name,
                page_number=page_number,
                page_image=rel_path,
                detected_title=None,
                clean_markdown="",
                important_visuals=[],
                warnings=[],
                model=vision_engine.model,
                base_url=vision_engine.base_url,
                status="failed",
                error=str(exc),
            )
        pages.append(page_record)
        if page_record.status == "ok":
            crops.extend(crop_visuals_for_page(paths, page_record))
        warnings.extend(page_record.warnings)

    write_jsonl(paths.pages_jsonl, pages)
    write_jsonl(paths.crops_jsonl, crops)
    assemble_pdf_markdown(paths, source.file_name, pages, crops)
    audit = PDFMarkdownAudit(
        source_id=source.source_id,
        source_file=source.file_name,
        page_count=len(rendered),
        render_dpi=dpi,
        model=vision_engine.model,
        base_url=vision_engine.base_url,
        started_at=started_at,
        finished_at=now_iso(),
        successful_pages=sum(1 for page in pages if page.status == "ok"),
        failed_pages=[page.page_number for page in pages if page.status == "failed"],
        crop_count=len(crops),
        warnings=warnings,
    )
    paths.audit_json.write_text(
        json.dumps(audit.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return audit


def load_source_index_for_pdf_md(tmp_root: Path) -> list[SourceIndexRecord]:
    path = tmp_root / "source-index.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} does not exist; run `uv run zafu-orch build-source-index` first")
    data = json.loads(path.read_text(encoding="utf-8"))
    return [SourceIndexRecord(**row) for row in data]


def filter_sources(sources: list[SourceIndexRecord], source_id: str | None) -> list[SourceIndexRecord]:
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
