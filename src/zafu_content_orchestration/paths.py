from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DOC_ROOT = PROJECT_ROOT / "doc"
SOURCE_PDF_DIR = DOC_ROOT / "源材料"
CONTENT_ROOT = PROJECT_ROOT / "src" / "content" / "strategy" / "zafu"
TMP_ROOT = PROJECT_ROOT / ".tmp-analysis" / "zafu-content-orchestration"
REPORT_ROOT = PROJECT_ROOT / "docs" / "superpowers" / "reports" / "zafu-content"
PROMPT_ROOT = PROJECT_ROOT / "docs" / "superpowers" / "prompts" / "zafu-content"


def build_tmp_subdirs() -> dict[str, Path]:
    return {
        "page_text": TMP_ROOT / "page-text",
        "ocr": TMP_ROOT / "ocr",
        "ocr_renders": TMP_ROOT / "ocr-renders",
        "extractions": TMP_ROOT / "extractions",
        "validations": TMP_ROOT / "validations",
        "image_decisions": TMP_ROOT / "image-decisions",
        "crops": TMP_ROOT / "crops",
        "drafts": TMP_ROOT / "drafts",
        "pdf_md": TMP_ROOT / "pdf-md",
    }
