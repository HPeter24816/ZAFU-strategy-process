import json
from pathlib import Path

import pytest

from zafu_content_orchestration.verify import (
    verify_heading_count,
    verify_no_placeholders,
    verify_ocr_artifacts,
)


def test_verify_heading_count_rejects_too_few_topic_sections(tmp_path: Path):
    page = tmp_path / "index.md"
    page.write_text("---\ntitle: 测试页\n---\n\n## 只有一个标题\n", encoding="utf-8")
    with pytest.raises(ValueError):
        verify_heading_count(page)


def test_verify_no_placeholders_rejects_todo_text(tmp_path: Path):
    page = tmp_path / "index.md"
    page.write_text("---\ntitle: 测试页\n---\n\nTODO\n", encoding="utf-8")
    with pytest.raises(ValueError):
        verify_no_placeholders(page)


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )


def test_verify_ocr_artifacts_accepts_matching_page_text_audit_and_render(tmp_path: Path):
    (tmp_path / "ocr-renders").mkdir()
    (tmp_path / "ocr-renders" / "SRC-001-p2.png").write_bytes(b"rendered")
    _write_jsonl(
        tmp_path / "page-text" / "SRC-001.jsonl",
        [
            {
                "source_id": "SRC-001",
                "source_file": "sample.pdf",
                "page_number": 2,
                "raw_char_count": 2,
                "cleaned_char_count": 120,
                "text_status": "clean_text",
                "cleaned_text": "OCR 后得到的可用正文",
                "removed_patterns": [],
                "needs_image_review": False,
                "needs_ocr": False,
                "likely_visual_type": "map_or_screenshot",
                "native_cleaned_char_count": 2,
                "ocr_cleaned_char_count": 120,
                "text_source": "ocr",
                "ocr_attempted": True,
                "ocr_status": "used",
                "ocr_audit_rel_path": "ocr/SRC-001.jsonl",
            }
        ],
    )
    _write_jsonl(
        tmp_path / "ocr" / "SRC-001.jsonl",
        [
            {
                "source_id": "SRC-001",
                "source_file": "sample.pdf",
                "page_number": 2,
                "trigger_reasons": ["native_below_80_non_ws_chars"],
                "render_rel_path": "ocr-renders/SRC-001-p2.png",
                "native_raw_text": "地图",
                "native_cleaned_text": "地图",
                "ocr_raw_text": "OCR 后得到的可用正文",
                "ocr_cleaned_text": "OCR 后得到的可用正文",
                "selected_text_source": "ocr",
                "selected_text": "OCR 后得到的可用正文",
                "model": "vision-model",
                "base_url": "https://example.test/v1",
                "interface": "chat.completions",
                "status": "used",
                "error_message": "",
            }
        ],
    )

    verify_ocr_artifacts(tmp_path)


def test_verify_ocr_artifacts_rejects_missing_audit_file(tmp_path: Path):
    _write_jsonl(
        tmp_path / "page-text" / "SRC-001.jsonl",
        [
            {
                "source_id": "SRC-001",
                "source_file": "sample.pdf",
                "page_number": 1,
                "raw_char_count": 10,
                "cleaned_char_count": 10,
                "text_status": "ocr_required",
                "cleaned_text": "地图",
                "removed_patterns": [],
                "needs_image_review": True,
                "needs_ocr": True,
                "likely_visual_type": "map_or_screenshot",
                "native_cleaned_char_count": 10,
                "ocr_cleaned_char_count": 0,
                "text_source": "native",
                "ocr_attempted": False,
                "ocr_status": "skipped_unconfigured",
                "ocr_audit_rel_path": "ocr/SRC-001.jsonl",
            }
        ],
    )

    with pytest.raises(ValueError):
        verify_ocr_artifacts(tmp_path)
