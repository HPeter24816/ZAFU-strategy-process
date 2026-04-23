import json

import pytest

from zafu_content_orchestration.models import (
    ExtractionRecord,
    OCRAuditRecord,
    PageTextRecord,
    SourceIndexRecord,
)


def test_source_index_requires_page_count_and_duplicate_status():
    record = SourceIndexRecord(
        source_id="SRC-001",
        file_name="sample.pdf",
        relative_path="doc/源材料/sample.pdf",
        sha256="abc",
        page_count=2,
        duplicate_status="canonical",
        canonical_source_id="SRC-001",
        likely_topics=["dormitory"],
        contains_new_student_only_content=False,
        image_heavy_pages=[],
        text_status_summary="pending",
    )
    assert record.duplicate_status == "canonical"


def test_extraction_record_rejects_missing_topic_slug():
    with pytest.raises(Exception):
        ExtractionRecord(
            record_id="REC-001",
            source_id="SRC-001",
            source_file="sample.pdf",
            page_start=1,
            page_end=1,
            section_slug="daily-life",
            topic_slug="",
            content_type="guide",
            timeliness="permanent",
            audience=["全体学生"],
            campus=["双校区"],
            stage=["在校"],
            block_type="intro",
            block_title="页面简介",
            fact_kind="overview",
            fact_text="宿舍概览",
            supporting_evidence=["p1"],
            contacts=[],
            entry_links=[],
            new_student_reuse="general_reusable",
            suggested_output="topic_index",
            needs_validation=False,
            validation_reason="",
            confidence="high",
            main_agent_notes="",
        )


def test_page_text_record_accepts_ocr_provenance_fields():
    record = PageTextRecord(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=3,
        raw_char_count=12,
        cleaned_char_count=96,
        text_status="clean_text",
        cleaned_text="OCR 后得到的可用正文" * 8,
        removed_patterns=[],
        needs_image_review=False,
        needs_ocr=False,
        likely_visual_type="mixed",
        native_cleaned_char_count=12,
        ocr_cleaned_char_count=96,
        text_source="ocr",
        ocr_attempted=True,
        ocr_status="used",
        ocr_audit_rel_path="ocr/SRC-001.jsonl",
    )

    assert record.text_source == "ocr"
    assert record.ocr_status == "used"
    assert record.ocr_audit_rel_path == "ocr/SRC-001.jsonl"


def test_ocr_audit_record_contract_excludes_api_key():
    audit = OCRAuditRecord(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=3,
        trigger_reasons=["native_below_80_non_ws_chars"],
        render_rel_path="ocr-renders/SRC-001-p3.png",
        native_raw_text="地图",
        native_cleaned_text="地图",
        ocr_raw_text="OCR 原文",
        ocr_cleaned_text="OCR 原文",
        selected_text_source="ocr",
        selected_text="OCR 原文",
        model="vision-model",
        base_url="https://example.test/v1",
        interface="chat.completions",
        status="used",
        error_message="",
    )

    payload = audit.model_dump()
    assert "api_key" not in payload
    assert "OPENAI_API_KEY" not in json.dumps(payload, ensure_ascii=False)
