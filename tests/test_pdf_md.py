from __future__ import annotations

import json
from pathlib import Path

import fitz
import pytest
from PIL import Image
from pydantic import ValidationError

from zafu_content_orchestration.models import (
    PDFMarkdownAudit,
    PDFMarkdownCropRecord,
    PDFMarkdownPageRecord,
    PDFMarkdownVisual,
    SourceIndexRecord,
)
from zafu_content_orchestration.paths import build_tmp_subdirs
from zafu_content_orchestration.pdf_md import (
    OpenAICompatiblePageVision,
    PDFMarkdownSettings,
    assemble_pdf_markdown,
    build_pdf_markdown_for_source,
    build_pdf_markdown_batch,
    build_pdf_md_package_paths,
    clamp_crop_box,
    crop_visuals_for_page,
    filter_sources,
    load_pdf_markdown_settings,
    load_source_index_for_pdf_md,
    page_image_path,
    page_image_rel_path,
    parse_page_vision_response,
    render_pdf_pages,
    write_jsonl,
)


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
        crop_image="assets/page-001-crop-01.png",
        crop_box=[10, 20, 110, 140],
        visual_type="map",
        caption="校园地图",
        reason="地图包含位置关系",
        confidence="medium",
    )

    assert record.crop_image.startswith("assets/")
    assert record.crop_box == [10, 20, 110, 140]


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
    image_path = page_image_path(paths, 1)
    Image.new("RGB", (200, 100), "white").save(image_path)
    page = PDFMarkdownPageRecord(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=1,
        page_image="assets/page-001.png",
        detected_title=None,
        clean_markdown="text",
        important_visuals=[
            PDFMarkdownVisual(
                visual_type="map",
                reason="useful",
                caption="地图",
                crop_box={"x": 10, "y": 20, "width": 50, "height": 40},
                confidence="high",
            ),
            PDFMarkdownVisual(
                visual_type="decorative",
                reason="too small",
                caption="装饰",
                crop_box={"x": 1, "y": 1, "width": 2, "height": 2},
                confidence="low",
            ),
        ],
        warnings=[],
        model="vision-model",
        base_url="https://example.test/v1",
        status="ok",
        error=None,
    )

    crops = crop_visuals_for_page(paths, page)

    assert len(crops) == 1
    assert crops[0].crop_image == "assets/page-001-crop-01.png"
    assert (paths.root / crops[0].crop_image).exists()


def test_render_pdf_pages_writes_page_images(tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    document = fitz.open()
    page = document.new_page(width=100, height=80)
    page.insert_text((10, 20), "hello")
    document.save(pdf_path)
    document.close()
    paths = build_pdf_md_package_paths("SRC-001", tmp_path / "tmp")

    rendered = render_pdf_pages(pdf_path, paths, dpi=72, max_pages=1)

    assert rendered == [paths.assets / "page-001.png"]
    assert rendered[0].exists()


def test_load_pdf_markdown_settings_requires_openai_env(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("OPENAI_MODEL", "vision-model")

    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        load_pdf_markdown_settings()


def test_parse_page_vision_response_extracts_json_payload():
    record = parse_page_vision_response(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=1,
        page_image="assets/page-001.png",
        model="vision-model",
        base_url="https://example.test/v1",
        content='```json\n{"detected_title":"标题","clean_markdown":"## 标题","important_visuals":[],"warnings":[]}\n```',
    )

    assert record.detected_title == "标题"
    assert record.clean_markdown == "## 标题"
    assert record.status == "ok"


def test_write_jsonl_preserves_chinese_content(tmp_path):
    path = tmp_path / "records.jsonl"
    record = PDFMarkdownPageRecord(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=1,
        page_image="assets/page-001.png",
        detected_title="标题",
        clean_markdown="中文正文",
        important_visuals=[],
        warnings=[],
        model="vision-model",
        base_url="https://example.test/v1",
        status="ok",
        error=None,
    )

    write_jsonl(path, [record])

    assert "中文正文" in path.read_text(encoding="utf-8")
    assert len(path.read_text(encoding="utf-8").splitlines()) == 1


def test_openai_compatible_page_vision_builds_payload(monkeypatch, tmp_path):
    captured = {}

    class FakeCompletions:
        def create(self, **kwargs):
            captured.update(kwargs)

            class Message:
                content = '{"clean_markdown":"text","important_visuals":[],"warnings":[]}'

            class Choice:
                message = Message()

            class Response:
                choices = [Choice()]

            return Response()

    class FakeClient:
        def __init__(self, api_key, base_url):
            captured["api_key"] = api_key
            captured["base_url"] = base_url
            self.chat = type("Chat", (), {"completions": FakeCompletions()})()

    monkeypatch.setattr("zafu_content_orchestration.pdf_md.OpenAI", FakeClient)
    settings = PDFMarkdownSettings(
        api_key="secret-key",
        base_url="https://example.test/v1",
        model="vision-model",
    )
    image_path = tmp_path / "page.png"
    Image.new("RGB", (10, 10), "white").save(image_path)

    content = OpenAICompatiblePageVision(settings).recognize_page(image_path)

    assert content == '{"clean_markdown":"text","important_visuals":[],"warnings":[]}'
    assert captured["model"] == "vision-model"
    assert captured["api_key"] == "secret-key"
    assert captured["base_url"] == "https://example.test/v1"
    assert "data:image/png;base64," in json.dumps(captured, ensure_ascii=False)


def test_assemble_pdf_markdown_groups_pages_and_crops(tmp_path):
    paths = build_pdf_md_package_paths("SRC-001", tmp_path)
    paths.root.mkdir(parents=True)
    pages = [
        PDFMarkdownPageRecord(
            source_id="SRC-001",
            source_file="sample.pdf",
            page_number=1,
            page_image="assets/page-001.png",
            detected_title="第一页",
            clean_markdown="## 第一页\n\n正文",
            important_visuals=[],
            warnings=[],
            model="vision-model",
            base_url="https://example.test/v1",
            status="ok",
            error=None,
        )
    ]
    crops = [
        PDFMarkdownCropRecord(
            source_id="SRC-001",
            source_file="sample.pdf",
            page_number=1,
            page_image="assets/page-001.png",
            crop_image="assets/page-001-crop-01.png",
            crop_box=[1, 2, 30, 40],
            visual_type="qr_code",
            caption="入口二维码",
            reason="提供入口",
            confidence="high",
        )
    ]

    assemble_pdf_markdown(paths, "sample.pdf", pages, crops)

    markdown = paths.index_md.read_text(encoding="utf-8")
    assert "# sample.pdf" in markdown
    assert "## Page 1" in markdown
    assert "![Page 1](assets/page-001.png)" in markdown
    assert "![入口二维码](assets/page-001-crop-01.png)" in markdown
    assert "## 第一页" in markdown


class FakeVisionEngine:
    model = "vision-model"
    base_url = "https://example.test/v1"

    def recognize_page(self, image_path: Path) -> str:
        page_number = int(image_path.stem.split("-")[-1])
        return json.dumps(
            {
                "detected_title": f"第{page_number}页",
                "clean_markdown": f"## 第{page_number}页\n\n正文",
                "important_visuals": [
                    {
                        "visual_type": "map",
                        "reason": "有位置关系",
                        "caption": "地图",
                        "crop_box": {"x": 1, "y": 1, "width": 20, "height": 20},
                        "confidence": "high",
                    }
                ],
                "warnings": [],
            },
            ensure_ascii=False,
        )


def test_build_pdf_markdown_for_source_writes_package(tmp_path):
    pdf_dir = tmp_path / "docs" / "源材料"
    pdf_dir.mkdir(parents=True)
    pdf_path = pdf_dir / "sample.pdf"
    document = fitz.open()
    page = document.new_page(width=100, height=80)
    page.insert_text((10, 20), "hello")
    document.save(pdf_path)
    document.close()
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
        vision_engine=FakeVisionEngine(),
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
