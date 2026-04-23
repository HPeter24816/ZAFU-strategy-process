import json
from pathlib import Path

from zafu_content_orchestration.ocr import OCRSettings
from zafu_content_orchestration.page_text import classify_page, clean_page_text
from zafu_content_orchestration.page_text import process_extracted_page


def test_clean_page_text_removes_known_export_noise():
    raw = "www.wechat2pdf.com 微信文章在线转PDF 美团外卖节超省领券 图书馆开放时间 8:00-22:00"
    cleaned, removed = clean_page_text(raw)
    assert "wechat2pdf" not in cleaned
    assert "图书馆开放时间" in cleaned
    assert removed


def test_classify_page_marks_short_visual_page_for_review():
    cleaned = "地图"
    record = classify_page(
        source_id="SRC-001",
        source_file="map.pdf",
        page_number=2,
        raw_text="地图",
        cleaned_text=cleaned,
        removed_patterns=[],
    )
    assert record.text_status in {"ocr_required", "image_only"}
    assert record.needs_image_review is True


class FakeOcrEngine:
    def __init__(self, text: str | None = None, error: Exception | None = None) -> None:
        self.settings = OCRSettings(
            api_key="secret-token",
            base_url="https://example.test/v1",
            model="vision-model",
        )
        self.text = text
        self.error = error
        self.calls: list[Path] = []

    def transcribe_image(self, image_path: Path) -> str:
        self.calls.append(image_path)
        if self.error is not None:
            raise self.error
        return self.text or ""


def _render_stub(pdf_path: Path, page_number: int, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(b"rendered-png")
    return output_path


def test_process_extracted_page_skips_ocr_when_unconfigured(tmp_path):
    result = process_extracted_page(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=2,
        raw_text="地图",
        pdf_path=tmp_path / "sample.pdf",
        ocr_engine=None,
        render_page=_render_stub,
        tmp_root=tmp_path,
    )

    assert result.page_record.ocr_attempted is False
    assert result.page_record.ocr_status == "skipped_unconfigured"
    assert result.page_record.text_source == "native"
    assert result.audit_record.status == "skipped_unconfigured"
    assert result.audit_record.render_rel_path is None
    assert "native_below_80_non_ws_chars" in result.audit_record.trigger_reasons


def test_process_extracted_page_uses_ocr_when_it_improves_text(tmp_path):
    engine = FakeOcrEngine(text="浙江农林大学东湖校区地图，包含图书馆、食堂、宿舍区和校门方位。" * 4)

    result = process_extracted_page(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=2,
        raw_text="地图",
        pdf_path=tmp_path / "sample.pdf",
        ocr_engine=engine,
        render_page=_render_stub,
        tmp_root=tmp_path,
    )

    assert result.page_record.ocr_attempted is True
    assert result.page_record.ocr_status == "used"
    assert result.page_record.text_source == "ocr"
    assert result.page_record.text_status == "clean_text"
    assert result.audit_record.render_rel_path == "ocr-renders/SRC-001-p2.png"
    assert (tmp_path / result.audit_record.render_rel_path).exists()
    assert "secret-token" not in json.dumps(result.audit_record.model_dump(), ensure_ascii=False)


def test_process_extracted_page_records_ocr_failure_and_falls_back_to_native(tmp_path):
    engine = FakeOcrEngine(error=RuntimeError("provider timeout"))

    result = process_extracted_page(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=2,
        raw_text="地图",
        pdf_path=tmp_path / "sample.pdf",
        ocr_engine=engine,
        render_page=_render_stub,
        tmp_root=tmp_path,
    )

    assert result.page_record.ocr_attempted is True
    assert result.page_record.ocr_status == "failed"
    assert result.page_record.text_source == "native"
    assert result.audit_record.error_message == "provider timeout"
    assert result.audit_record.selected_text == "地图"
