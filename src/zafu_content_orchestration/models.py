from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from zafu_content_orchestration.constants import (
    ContentType,
    CoverageStatus,
    DuplicateStatus,
    OCRInterface,
    OCRStatus,
    TextSource,
    TextStatus,
    ValidationIssueType,
)


class Contact(BaseModel):
    name: str
    phone: str | None = None
    location: str | None = None
    remark: str | None = None


class EntryLink(BaseModel):
    label: str
    url: str | None = None
    path_hint: str | None = None


class BasePageSpec(BaseModel):
    file_path: Path
    route_path: str
    section_slug: str
    topic_slug: str
    title: str
    nav_l1: str
    nav_l2: str
    nav_l3: str | None = None
    content_type: ContentType
    is_topic_page: bool


class SourceIndexRecord(BaseModel):
    source_id: str
    file_name: str
    relative_path: str
    sha256: str
    page_count: int
    duplicate_status: DuplicateStatus
    canonical_source_id: str
    likely_topics: list[str]
    contains_new_student_only_content: bool
    image_heavy_pages: list[int]
    text_status_summary: str


class DuplicateGroup(BaseModel):
    group_id: str
    canonical_source_id: str
    exact_duplicate_source_ids: list[str]
    variant_candidate_source_ids: list[str]
    resolution_status: Literal["exact_only", "variant_pending", "variant_resolved"]
    resolution_notes: str


class PageTextRecord(BaseModel):
    source_id: str
    source_file: str
    page_number: int
    raw_char_count: int
    cleaned_char_count: int
    text_status: TextStatus
    cleaned_text: str
    removed_patterns: list[str]
    needs_image_review: bool
    needs_ocr: bool
    likely_visual_type: str
    native_cleaned_char_count: int = 0
    ocr_cleaned_char_count: int = 0
    text_source: TextSource = "native"
    ocr_attempted: bool = False
    ocr_status: OCRStatus = "not_needed"
    ocr_audit_rel_path: str = ""


class OCRAuditRecord(BaseModel):
    source_id: str
    source_file: str
    page_number: int
    trigger_reasons: list[str]
    render_rel_path: str | None = None
    native_raw_text: str
    native_cleaned_text: str
    ocr_raw_text: str
    ocr_cleaned_text: str
    selected_text_source: TextSource
    selected_text: str
    model: str
    base_url: str
    interface: OCRInterface = "chat.completions"
    status: OCRStatus
    error_message: str


class PDFMarkdownVisual(BaseModel):
    visual_type: str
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
    important_visuals: list[PDFMarkdownVisual]
    warnings: list[str]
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
    crop_box: list[int]
    visual_type: str
    caption: str
    reason: str
    confidence: Literal["high", "medium", "low"]


class PDFMarkdownAudit(BaseModel):
    source_id: str
    source_file: str
    page_count: int
    render_dpi: int
    model: str
    base_url: str
    started_at: str
    finished_at: str
    successful_pages: int
    failed_pages: list[int]
    crop_count: int
    warnings: list[str]


class ExtractionRecord(BaseModel):
    record_id: str
    source_id: str
    source_file: str
    page_start: int
    page_end: int
    section_slug: str
    topic_slug: str
    content_type: ContentType
    timeliness: Literal["permanent", "term", "annual", "temporary"]
    audience: list[str]
    campus: list[str]
    stage: list[str]
    block_type: str
    block_title: str
    fact_kind: str
    fact_text: str
    supporting_evidence: list[str]
    contacts: list[Contact]
    entry_links: list[EntryLink]
    new_student_reuse: Literal["general_reusable", "new_student_only", "needs_review"]
    suggested_output: Literal[
        "topic_index",
        "topic_details",
        "secondary_topic_index",
        "secondary_topic_detail",
        "exclude",
    ]
    needs_validation: bool
    validation_reason: str
    confidence: Literal["high", "medium", "low"]
    main_agent_notes: str

    @field_validator("topic_slug")
    @classmethod
    def topic_slug_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("topic_slug must not be blank")
        return value


class ValidationRecord(BaseModel):
    validation_id: str
    record_ids: list[str]
    issue_type: ValidationIssueType
    fact_under_review: str
    decision: Literal["keep", "merge", "discard", "needs_main_agent_review"]
    winning_source_ids: list[str]
    resolution_text: str
    confidence: Literal["high", "medium", "low"]


class DraftSourceMapEntry(BaseModel):
    page_path: str
    heading: str
    block_type: str
    record_ids: list[str]
    source_ids: list[str]
    page_spans: list[str]
    validation_ids: list[str]


class PageMetadata(BaseModel):
    id: str
    title: str
    slug: str
    section_slug: str
    topic_slug: str
    content_type: ContentType
    nav_l1: str
    nav_l2: str
    nav_l3: str | None = None
    audience: list[str]
    campus: list[str]
    stage: list[str]
    timeliness: Literal["permanent", "term", "annual", "temporary"]
    status: Literal["draft", "reviewed", "published", "archived"]
    summary: str
    keywords: list[str]
    source_docs: list[str]
    cross_verified_by: list[str]
    last_verified_at: str
    effective_start: str | None = None
    effective_end: str | None = None
    contacts: list[Contact] = Field(default_factory=list)
    entry_links: list[EntryLink] = Field(default_factory=list)


class ImageDecisionRecord(BaseModel):
    image_id: str
    source_id: str
    source_file: str
    page_number: int
    visual_type: str
    decision: Literal["keep", "discard", "needs_main_agent_review"]
    decision_reason: str
    crop_box: list[int] | None = None
    target_section_slug: str
    target_topic_slug: str
    target_heading: str
    staging_path: str
    confidence: Literal["high", "medium", "low"]


class SourceCoverageRecord(BaseModel):
    source_id: str
    file_name: str
    coverage_status: CoverageStatus
    canonical_source_id: str
    used_in_pages: list[str]
    reason: str


class PageSourceRecord(BaseModel):
    page_path: str
    section_slug: str
    topic_slug: str
    heading: str
    record_ids: list[str]
    source_ids: list[str]
    page_spans: list[str]
    validation_ids: list[str]


class ImageManifestRecord(BaseModel):
    image_id: str
    source_id: str
    source_file: str
    page_number: int
    crop_box: list[int] | None = None
    decision_reason: str
    target_page_path: str
    target_heading: str
    final_rel_path: str
    confidence: Literal["high", "medium", "low"]
