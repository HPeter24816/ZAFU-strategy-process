from __future__ import annotations

import re
from dataclasses import dataclass

from zafu_content_orchestration.constants import TextSource, TextStatus
from zafu_content_orchestration.models import PageTextRecord


MIN_NATIVE_NON_WS_CHARS = 80


@dataclass(frozen=True)
class OcrTriggerDecision:
    should_attempt: bool
    reasons: list[str]


@dataclass(frozen=True)
class TextSelection:
    text_source: TextSource
    cleaned_text: str


def non_whitespace_len(text: str) -> int:
    return len(re.sub(r"\s+", "", text or ""))


def should_attempt_ocr(record: PageTextRecord) -> OcrTriggerDecision:
    if record.text_status == "discarded_visual":
        return OcrTriggerDecision(False, ["discarded_visual"])

    reasons: list[str] = []
    native_non_ws_chars = non_whitespace_len(record.cleaned_text)

    if native_non_ws_chars == 0:
        reasons.append("native_empty")
    if native_non_ws_chars < MIN_NATIVE_NON_WS_CHARS:
        reasons.append("native_below_80_non_ws_chars")
    if record.text_status in {"ocr_required", "image_only"}:
        reasons.append(f"initial_status_{record.text_status}")
    if (
        record.removed_patterns
        and record.raw_char_count > 0
        and record.cleaned_char_count < record.raw_char_count * 0.5
    ):
        reasons.append("quality_collapsed_after_noise_removal")

    unique_reasons = list(dict.fromkeys(reasons))
    return OcrTriggerDecision(bool(unique_reasons), unique_reasons)


def _fragment_key(fragment: str) -> str:
    return re.sub(r"\s+", "", fragment)


def _split_fragments(text: str) -> list[str]:
    return [fragment.strip() for fragment in re.split(r"[\r\n]+", text or "") if fragment.strip()]


def _dedupe_merge(native_cleaned_text: str, ocr_cleaned_text: str) -> str:
    fragments: list[str] = []
    keys: list[str] = []
    for fragment in [*_split_fragments(native_cleaned_text), *_split_fragments(ocr_cleaned_text)]:
        key = _fragment_key(fragment)
        if not key:
            continue
        if any(key == existing or key in existing or existing in key for existing in keys):
            continue
        fragments.append(fragment)
        keys.append(key)
    return "\n".join(fragments)


def select_final_text(native_cleaned_text: str, ocr_cleaned_text: str) -> TextSelection:
    native_text = (native_cleaned_text or "").strip()
    ocr_text = (ocr_cleaned_text or "").strip()
    native_len = non_whitespace_len(native_text)
    ocr_len = non_whitespace_len(ocr_text)

    if native_len == 0 and ocr_len == 0:
        return TextSelection("empty", "")
    if native_len > 0 and ocr_len == 0:
        return TextSelection("native", native_text)
    if native_len == 0 and ocr_len > 0:
        return TextSelection("ocr", ocr_text)

    if ocr_len >= max(MIN_NATIVE_NON_WS_CHARS, int(native_len * 1.25)):
        return TextSelection("ocr", ocr_text)

    merged_text = _dedupe_merge(native_text, ocr_text)
    merged_len = non_whitespace_len(merged_text)
    if merged_text not in {native_text, ocr_text} and merged_len > max(native_len, ocr_len):
        return TextSelection("merged", merged_text)

    return TextSelection("native", native_text)


def derive_final_text_status(initial_status: TextStatus, selected_text: str) -> TextStatus:
    selected_len = non_whitespace_len(selected_text)
    if selected_len >= MIN_NATIVE_NON_WS_CHARS:
        return "clean_text"
    if selected_len == 0:
        return "image_only" if initial_status == "image_only" else "ocr_required"
    if initial_status in {"ocr_required", "image_only"}:
        return "ocr_required"
    return initial_status
