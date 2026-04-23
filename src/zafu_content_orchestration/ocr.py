from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from zafu_content_orchestration.paths import TMP_ROOT


OCR_PROMPT = (
    "Transcribe this page image exactly. Return only visible text. "
    "Do not summarize, normalize, translate, infer missing words, or fill in cropped text. "
    "Preserve line breaks when they help tables, labels, steps, or app navigation paths."
)


@dataclass(frozen=True)
class OCRSettings:
    api_key: str
    base_url: str
    model: str


def load_ocr_settings(env: Mapping[str, str] | None = None) -> OCRSettings | None:
    values = os.environ if env is None else env
    api_key = values.get("OPENAI_API_KEY", "").strip()
    base_url = values.get("OPENAI_BASE_URL", "").strip()
    model = values.get("OPENAI_MODEL", "").strip()
    if not api_key or not base_url or not model:
        return None
    return OCRSettings(api_key=api_key, base_url=base_url, model=model)


def build_ocr_render_path(source_id: str, page_number: int, tmp_root: Path = TMP_ROOT) -> Path:
    return tmp_root / "ocr-renders" / f"{source_id}-p{page_number}.png"


def relative_to_tmp(path: Path, tmp_root: Path = TMP_ROOT) -> str:
    return path.relative_to(tmp_root).as_posix()


def _image_data_url(image_path: Path) -> str:
    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


class OpenAICompatibleOCR:
    def __init__(self, settings: OCRSettings, client: object | None = None) -> None:
        self.settings = settings
        if client is None:
            from openai import OpenAI

            client = OpenAI(api_key=settings.api_key, base_url=settings.base_url)
        self.client = client

    def transcribe_image(self, image_path: Path) -> str:
        response = self.client.chat.completions.create(
            model=self.settings.model,
            temperature=0,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": OCR_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {"url": _image_data_url(image_path)},
                        },
                    ],
                }
            ],
        )
        return response.choices[0].message.content or ""
