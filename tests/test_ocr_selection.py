from zafu_content_orchestration.models import PageTextRecord
from zafu_content_orchestration.ocr_selection import (
    derive_final_text_status,
    select_final_text,
    should_attempt_ocr,
)


def _record(
    cleaned_text: str,
    *,
    raw_char_count: int | None = None,
    cleaned_char_count: int | None = None,
    text_status: str = "clean_text",
    removed_patterns: list[str] | None = None,
) -> PageTextRecord:
    return PageTextRecord(
        source_id="SRC-001",
        source_file="sample.pdf",
        page_number=1,
        raw_char_count=len(cleaned_text) if raw_char_count is None else raw_char_count,
        cleaned_char_count=len(cleaned_text)
        if cleaned_char_count is None
        else cleaned_char_count,
        text_status=text_status,
        cleaned_text=cleaned_text,
        removed_patterns=[] if removed_patterns is None else removed_patterns,
        needs_image_review=False,
        needs_ocr=text_status in {"ocr_required", "image_only"},
        likely_visual_type="mixed",
    )


def test_should_attempt_ocr_for_short_native_text():
    decision = should_attempt_ocr(_record("地图", text_status="ocr_required"))

    assert decision.should_attempt is True
    assert "native_below_80_non_ws_chars" in decision.reasons
    assert "initial_status_ocr_required" in decision.reasons


def test_should_attempt_ocr_for_quality_collapse_after_noise_removal():
    decision = should_attempt_ocr(
        _record(
            "有效文字",
            raw_char_count=300,
            cleaned_char_count=4,
            text_status="noisy_text",
            removed_patterns=["www.wechat2pdf.com"],
        )
    )

    assert decision.should_attempt is True
    assert "quality_collapsed_after_noise_removal" in decision.reasons


def test_should_not_attempt_ocr_for_discarded_decorative_visual():
    decision = should_attempt_ocr(_record("", text_status="discarded_visual"))

    assert decision.should_attempt is False
    assert decision.reasons == ["discarded_visual"]


def test_select_final_text_prefers_ocr_when_it_substantially_improves_coverage():
    selection = select_final_text("地图", "浙江农林大学东湖校区地图，包含图书馆、食堂、宿舍区和校门方位。" * 4)

    assert selection.text_source == "ocr"
    assert "图书馆" in selection.cleaned_text


def test_select_final_text_merges_complementary_fragments_without_duplicates():
    selection = select_final_text("入口路径\n智慧浙农林", "智慧浙农林\n校园卡服务")

    assert selection.text_source == "merged"
    assert selection.cleaned_text.splitlines() == ["入口路径", "智慧浙农林", "校园卡服务"]


def test_select_final_text_returns_empty_when_both_sources_are_empty():
    selection = select_final_text("", "")

    assert selection.text_source == "empty"
    assert selection.cleaned_text == ""


def test_derive_final_text_status_becomes_clean_text_after_successful_ocr():
    status = derive_final_text_status("ocr_required", "OCR 后得到的可用正文" * 10)

    assert status == "clean_text"
