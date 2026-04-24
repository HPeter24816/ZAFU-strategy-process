from __future__ import annotations

import argparse
import json
from pathlib import Path

from zafu_content_orchestration.models import SourceIndexRecord
from zafu_content_orchestration.page_text import write_page_text_records
from zafu_content_orchestration.pdf_md import build_pdf_markdown_batch
from zafu_content_orchestration.paths import (
    CONTENT_ROOT,
    PROJECT_ROOT,
    REPORT_ROOT,
    SOURCE_PDF_DIR,
    TMP_ROOT,
)
from zafu_content_orchestration.verify import (
    verify_heading_count,
    verify_image_manifest_files,
    verify_no_placeholders,
    verify_ocr_artifacts,
    verify_page_sources_rows,
    verify_required_reports,
    verify_source_coverage_count,
)


def _load_source_index() -> list[SourceIndexRecord]:
    data = json.loads((TMP_ROOT / "source-index.json").read_text(encoding="utf-8"))
    return [SourceIndexRecord(**row) for row in data]


def main() -> None:
    parser = argparse.ArgumentParser(prog="zafu-orch")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("init-skeleton")
    subparsers.add_parser("build-source-index")
    subparsers.add_parser("extract-page-text")
    pdf_md_parser = subparsers.add_parser("build-pdf-md")
    pdf_md_parser.add_argument("--source-id")
    pdf_md_parser.add_argument("--force", action="store_true")
    pdf_md_parser.add_argument("--dpi", type=int, default=220)
    pdf_md_parser.add_argument("--max-pages", type=int)
    validate_parser = subparsers.add_parser("validate-artifact")
    validate_parser.add_argument(
        "--kind",
        choices=["extraction", "validation", "image-decision", "draft-sources"],
        required=True,
    )
    validate_parser.add_argument("--path", required=True)
    finalize_parser = subparsers.add_parser("finalize")
    finalize_parser.add_argument("--source-index", required=True)
    finalize_parser.add_argument("--duplicate-groups", required=True)
    finalize_parser.add_argument("--page-sources", required=True)
    finalize_parser.add_argument("--source-coverage", required=True)
    finalize_parser.add_argument("--image-manifest", required=True)
    subparsers.add_parser("verify-stage2")
    subparsers.add_parser("verify")
    args = parser.parse_args()

    if args.command == "init-skeleton":
        from zafu_content_orchestration.skeleton import write_skeleton

        created = write_skeleton()
        print(f"created {len(created)} files")
    elif args.command == "build-source-index":
        from zafu_content_orchestration.indexing import write_source_index

        source_index_path, duplicate_path = write_source_index()
        print(f"wrote {source_index_path}")
        print(f"wrote {duplicate_path}")
    elif args.command == "extract-page-text":
        written = write_page_text_records(_load_source_index(), PROJECT_ROOT)
        print(f"wrote {len(written)} page-text files")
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
    elif args.command == "validate-artifact":
        from zafu_content_orchestration.contracts import (
            validate_draft_sources,
            validate_jsonl_artifact,
        )

        path = Path(args.path)
        if args.kind == "draft-sources":
            validated = validate_draft_sources(path)
        else:
            validated = validate_jsonl_artifact(args.kind, path)
        print(f"validated {len(validated)} records")
    elif args.command == "finalize":
        from zafu_content_orchestration.finalize import (
            copy_json_report,
            write_image_manifest,
            write_page_sources_report,
            write_source_coverage_report,
        )

        copy_json_report(Path(args.source_index), "source-index.json")
        copy_json_report(Path(args.duplicate_groups), "duplicate-groups.json")
        page_sources = json.loads(Path(args.page_sources).read_text(encoding="utf-8"))
        source_coverage = json.loads(Path(args.source_coverage).read_text(encoding="utf-8"))
        image_manifest = json.loads(Path(args.image_manifest).read_text(encoding="utf-8"))
        REPORT_ROOT.mkdir(parents=True, exist_ok=True)
        write_page_sources_report(REPORT_ROOT / "page-sources.json", page_sources)
        write_source_coverage_report(REPORT_ROOT / "source-coverage.json", source_coverage)
        write_image_manifest(REPORT_ROOT / "image-manifest.json", image_manifest)
        print(f"wrote {REPORT_ROOT}")
    elif args.command == "verify-stage2":
        verify_ocr_artifacts(TMP_ROOT)
        print("stage 2 verification passed")
    elif args.command == "verify":
        for page in CONTENT_ROOT.rglob("index.md"):
            relative_parts = page.relative_to(CONTENT_ROOT).parts
            if len(relative_parts) == 3:
                verify_heading_count(page)
            verify_no_placeholders(page)
        verify_required_reports(REPORT_ROOT)
        verify_source_coverage_count(REPORT_ROOT, len(list(SOURCE_PDF_DIR.glob("*.pdf"))))
        verify_page_sources_rows(REPORT_ROOT)
        verify_image_manifest_files(REPORT_ROOT, CONTENT_ROOT)
        print("verification passed")
