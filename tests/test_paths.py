from zafu_content_orchestration.paths import (
    CONTENT_ROOT,
    REPORT_ROOT,
    SOURCE_PDF_DIR,
    TMP_ROOT,
    build_tmp_subdirs,
)


def test_repo_paths_resolve_expected_locations():
    assert SOURCE_PDF_DIR.name == "源材料"
    assert CONTENT_ROOT.as_posix().endswith("src/content/strategy/zafu")
    assert REPORT_ROOT.as_posix().endswith("docs/superpowers/reports/zafu-content")


def test_build_tmp_subdirs_returns_stage_tree():
    subdirs = build_tmp_subdirs()
    assert subdirs["page_text"] == TMP_ROOT / "page-text"
    assert subdirs["ocr"] == TMP_ROOT / "ocr"
    assert subdirs["ocr_renders"] == TMP_ROOT / "ocr-renders"
    assert subdirs["extractions"] == TMP_ROOT / "extractions"
    assert subdirs["validations"] == TMP_ROOT / "validations"
    assert subdirs["image_decisions"] == TMP_ROOT / "image-decisions"
    assert subdirs["crops"] == TMP_ROOT / "crops"
    assert subdirs["drafts"] == TMP_ROOT / "drafts"
