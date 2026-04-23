from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from pypdf import PdfReader

from zafu_content_orchestration.constants import NOISE_PATTERNS
from zafu_content_orchestration.images import render_page_png
from zafu_content_orchestration.models import OCRAuditRecord, PageTextRecord, SourceIndexRecord
from zafu_content_orchestration.ocr import (
    OpenAICompatibleOCR,
    build_ocr_render_path,
    load_ocr_settings,
    relative_to_tmp,
)
from zafu_content_orchestration.ocr_selection import (
    derive_final_text_status,
    non_whitespace_len,
    select_final_text,
    should_attempt_ocr,
)
from zafu_content_orchestration.paths import TMP_ROOT


RenderPage = Callable[[Path, int, Path], Path]


@dataclass(frozen=True)
class ProcessedPageText:
    page_record: PageTextRecord
    audit_record: OCRAuditRecord


def clean_page_text(raw_text: str) -> tuple[str, list[str]]:
    cleaned = raw_text or ""
    removed: list[str] = []
    for pattern in NOISE_PATTERNS:
        if pattern in cleaned:
            cleaned = cleaned.replace(pattern, " ")
            removed.append(pattern)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned, removed


def classify_page(
    *,
    source_id: str,
    source_file: str,
    page_number: int,
    raw_text: str,
    cleaned_text: str,
    removed_patterns: list[str],
) -> PageTextRecord:
    raw_char_count = len(raw_text.strip())
    cleaned_char_count = len(cleaned_text.strip())
    likely_visual_type = "unknown"
    text_status = "clean_text"
    needs_image_review = False
    needs_ocr = False

    if cleaned_char_count == 0 and raw_char_count == 0:
        text_status = "image_only"
        likely_visual_type = "image_only"
        needs_image_review = True
        needs_ocr = True
    elif cleaned_char_count < 80:
        text_status = "ocr_required"
        likely_visual_type = "map_or_screenshot"
        needs_image_review = True
        needs_ocr = True
    elif removed_patterns and cleaned_char_count < raw_char_count * 0.5:
        text_status = "noisy_text"
        likely_visual_type = "mixed"
        needs_image_review = True
        needs_ocr = True
    elif "地图" in cleaned_text or "路线" in cleaned_text:
        likely_visual_type = "map"

    return PageTextRecord(
        source_id=source_id,
        source_file=source_file,
        page_number=page_number,
        raw_char_count=raw_char_count,
        cleaned_char_count=cleaned_char_count,
        text_status=text_status,
        cleaned_text=cleaned_text,
        removed_patterns=removed_patterns,
        needs_image_review=needs_image_review,
        needs_ocr=needs_ocr,
        likely_visual_type=likely_visual_type,
        native_cleaned_char_count=cleaned_char_count,
        ocr_cleaned_char_count=0,
        text_source="native" if non_whitespace_len(cleaned_text) else "empty",
        ocr_attempted=False,
        ocr_status="not_needed",
        ocr_audit_rel_path="",
    )


def _ocr_metadata(ocr_engine: OpenAICompatibleOCR | None) -> tuple[str, str]:
    if ocr_engine is None:
        return "", ""
    return ocr_engine.settings.model, ocr_engine.settings.base_url


def process_extracted_page(
    *,
    source_id: str,
    source_file: str,
    page_number: int,
    raw_text: str,
    pdf_path: Path,
    ocr_engine: OpenAICompatibleOCR | None,
    render_page: RenderPage = render_page_png,
    tmp_root: Path = TMP_ROOT,
) -> ProcessedPageText:
    native_cleaned_text, removed_patterns = clean_page_text(raw_text)
    initial_record = classify_page(
        source_id=source_id,
        source_file=source_file,
        page_number=page_number,
        raw_text=raw_text,
        cleaned_text=native_cleaned_text,
        removed_patterns=removed_patterns,
    )
    decision = should_attempt_ocr(initial_record)
    model, base_url = _ocr_metadata(ocr_engine)
    ocr_raw_text = ""
    ocr_cleaned_text = ""
    error_message = ""
    render_rel_path: str | None = None
    ocr_attempted = False
    ocr_status = "not_needed"
    selection = select_final_text(native_cleaned_text, "")

    if decision.should_attempt and ocr_engine is None:
        ocr_status = "skipped_unconfigured"
    elif decision.should_attempt and ocr_engine is not None:
        render_path = build_ocr_render_path(source_id, page_number, tmp_root=tmp_root)
        render_rel_path = relative_to_tmp(render_path, tmp_root=tmp_root)
        try:
            render_page(pdf_path, page_number, render_path)
            ocr_attempted = True
            ocr_raw_text = ocr_engine.transcribe_image(render_path)
            ocr_cleaned_text, _ = clean_page_text(ocr_raw_text)
            selection = select_final_text(native_cleaned_text, ocr_cleaned_text)
            ocr_status = "used" if selection.text_source in {"ocr", "merged"} else "fallback_native"
        except Exception as exc:
            ocr_attempted = render_path.exists()
            error_message = str(exc)
            ocr_status = "failed"
            selection = select_final_text(native_cleaned_text, "")

    final_text = selection.cleaned_text
    final_char_count = len(final_text.strip())
    final_status = derive_final_text_status(initial_record.text_status, final_text)
    audit_rel_path = f"ocr/{source_id}.jsonl"

    page_record = initial_record.model_copy(
        update={
            "cleaned_char_count": final_char_count,
            "text_status": final_status,
            "cleaned_text": final_text,
            "needs_ocr": decision.should_attempt and ocr_status not in {"used", "fallback_native"},
            "native_cleaned_char_count": len(native_cleaned_text.strip()),
            "ocr_cleaned_char_count": len(ocr_cleaned_text.strip()),
            "text_source": selection.text_source,
            "ocr_attempted": ocr_attempted,
            "ocr_status": ocr_status,
            "ocr_audit_rel_path": audit_rel_path,
        }
    )
    audit_record = OCRAuditRecord(
        source_id=source_id,
        source_file=source_file,
        page_number=page_number,
        trigger_reasons=decision.reasons,
        render_rel_path=render_rel_path,
        native_raw_text=raw_text,
        native_cleaned_text=native_cleaned_text,
        ocr_raw_text=ocr_raw_text,
        ocr_cleaned_text=ocr_cleaned_text,
        selected_text_source=selection.text_source,
        selected_text=final_text,
        model=model,
        base_url=base_url,
        interface="chat.completions",
        status=ocr_status,
        error_message=error_message,
    )
    return ProcessedPageText(page_record=page_record, audit_record=audit_record)


def extract_page_records(
    source_record: SourceIndexRecord,
    project_root: Path,
    ocr_engine: OpenAICompatibleOCR | None = None,
    render_page: RenderPage = render_page_png,
    tmp_root: Path = TMP_ROOT,
) -> tuple[list[PageTextRecord], list[OCRAuditRecord]]:
    pdf_path = project_root / source_record.relative_path
    reader = PdfReader(str(pdf_path))
    page_records: list[PageTextRecord] = []
    audit_records: list[OCRAuditRecord] = []
    for page_number, page in enumerate(reader.pages, start=1):
        processed = process_extracted_page(
            source_id=source_record.source_id,
            source_file=source_record.file_name,
            page_number=page_number,
            raw_text=page.extract_text() or "",
            pdf_path=pdf_path,
            ocr_engine=ocr_engine,
            render_page=render_page,
            tmp_root=tmp_root,
        )
        page_records.append(processed.page_record)
        audit_records.append(processed.audit_record)
    return page_records, audit_records


def summarize_text_status(records: list[PageTextRecord]) -> str:
    counts = Counter(record.text_status for record in records)
    return ", ".join(f"{status}:{counts[status]}" for status in sorted(counts))


def _build_ocr_engine() -> OpenAICompatibleOCR | None:
    settings = load_ocr_settings()
    if settings is None:
        return None
    return OpenAICompatibleOCR(settings)


def write_page_text_records(source_index: list[SourceIndexRecord], project_root: Path) -> list[Path]:
    page_text_dir = TMP_ROOT / "page-text"
    ocr_dir = TMP_ROOT / "ocr"
    page_text_dir.mkdir(parents=True, exist_ok=True)
    ocr_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    ocr_engine = _build_ocr_engine()

    for source_record in source_index:
        if source_record.duplicate_status == "exact_duplicate":
            continue
        page_records, audit_records = extract_page_records(
            source_record,
            project_root,
            ocr_engine=ocr_engine,
            tmp_root=TMP_ROOT,
        )
        page_text_path = page_text_dir / f"{source_record.source_id}.jsonl"
        page_text_path.write_text(
            "\n".join(json.dumps(record.model_dump(), ensure_ascii=False) for record in page_records)
            + "\n",
            encoding="utf-8",
        )
        audit_path = ocr_dir / f"{source_record.source_id}.jsonl"
        audit_path.write_text(
            "\n".join(json.dumps(record.model_dump(), ensure_ascii=False) for record in audit_records)
            + "\n",
            encoding="utf-8",
        )
        written.append(page_text_path)
    return written
