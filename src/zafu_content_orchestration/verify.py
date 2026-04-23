from __future__ import annotations

import json
import re
from pathlib import Path


PLACEHOLDER_PATTERNS = ("TODO", "TBD", "待补充", "占位")
REQUIRED_REPORT_FILES = (
    "source-index.json",
    "duplicate-groups.json",
    "source-coverage.json",
    "page-sources.json",
    "image-manifest.json",
)


def verify_heading_count(path: Path) -> None:
    markdown = path.read_text(encoding="utf-8")
    heading_count = len(re.findall(r"^## ", markdown, flags=re.MULTILINE))
    if heading_count < 4 or heading_count > 8:
        raise ValueError(f"{path} must contain 4 to 8 H2 headings, found {heading_count}")


def verify_no_placeholders(path: Path) -> None:
    markdown = path.read_text(encoding="utf-8")
    for pattern in PLACEHOLDER_PATTERNS:
        if pattern in markdown:
            raise ValueError(f"{path} contains placeholder text: {pattern}")


def verify_required_reports(report_root: Path) -> None:
    missing = [name for name in REQUIRED_REPORT_FILES if not (report_root / name).exists()]
    if missing:
        raise ValueError(f"missing required audit reports: {', '.join(missing)}")


def verify_source_coverage_count(report_root: Path, expected_sources: int) -> None:
    rows = json.loads((report_root / "source-coverage.json").read_text(encoding="utf-8"))
    if len(rows) != expected_sources:
        raise ValueError(
            f"source-coverage.json must contain {expected_sources} rows, found {len(rows)}"
        )


def verify_page_sources_rows(report_root: Path) -> None:
    rows = json.loads((report_root / "page-sources.json").read_text(encoding="utf-8"))
    for row in rows:
        if not row["record_ids"]:
            raise ValueError(f"page-sources row missing record_ids for heading {row['heading']}")
        if not row["source_ids"]:
            raise ValueError(f"page-sources row missing source_ids for heading {row['heading']}")


def verify_image_manifest_files(report_root: Path, content_root: Path) -> None:
    rows = json.loads((report_root / "image-manifest.json").read_text(encoding="utf-8"))
    for row in rows:
        if not row["target_heading"] or not row["source_id"]:
            raise ValueError(f"incomplete image manifest row: {row}")
        final_rel_path = row["final_rel_path"]
        if not (content_root / final_rel_path).exists():
            raise ValueError(f"missing final image file: {final_rel_path}")


def _read_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def verify_ocr_artifacts(tmp_root: Path) -> None:
    page_text_dir = tmp_root / "page-text"
    ocr_dir = tmp_root / "ocr"
    if not page_text_dir.exists():
        raise ValueError(f"missing page-text directory: {page_text_dir}")
    if not ocr_dir.exists():
        raise ValueError(f"missing ocr directory: {ocr_dir}")

    for page_text_path in sorted(page_text_dir.glob("*.jsonl")):
        audit_path = ocr_dir / page_text_path.name
        if not audit_path.exists():
            raise ValueError(f"missing OCR audit file for {page_text_path.name}")

        page_rows = _read_jsonl(page_text_path)
        audit_rows = _read_jsonl(audit_path)
        if len(page_rows) != len(audit_rows):
            raise ValueError(
                f"{page_text_path.name} has {len(page_rows)} page rows but {len(audit_rows)} OCR audit rows"
            )

        audit_by_page = {row["page_number"]: row for row in audit_rows}
        for page_row in page_rows:
            page_number = page_row["page_number"]
            audit_row = audit_by_page.get(page_number)
            if audit_row is None:
                raise ValueError(f"missing OCR audit row for {page_text_path.name} page {page_number}")
            if page_row["ocr_audit_rel_path"] != f"ocr/{page_text_path.name}":
                raise ValueError(f"bad ocr_audit_rel_path for {page_text_path.name} page {page_number}")
            if page_row["ocr_attempted"]:
                render_rel_path = audit_row.get("render_rel_path")
                if not render_rel_path:
                    raise ValueError(f"missing OCR render path for attempted page {page_number}")
                if not (tmp_root / render_rel_path).exists():
                    raise ValueError(f"missing OCR render file: {render_rel_path}")
            if page_row["ocr_status"] in {"used", "failed", "fallback_native"}:
                if not audit_row.get("model") or not audit_row.get("base_url"):
                    raise ValueError(f"missing OCR model/base_url for {page_text_path.name} page {page_number}")
