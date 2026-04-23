from __future__ import annotations

from types import SimpleNamespace

from zafu_content_orchestration.ocr import (
    OCRSettings,
    OpenAICompatibleOCR,
    build_ocr_render_path,
    load_ocr_settings,
    relative_to_tmp,
)


class FakeCompletions:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="OCR文字"))]
        )


def test_load_ocr_settings_returns_none_when_required_env_is_missing(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("OPENAI_MODEL", "vision-model")

    assert load_ocr_settings() is None


def test_load_ocr_settings_reads_openai_compatible_env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("OPENAI_MODEL", "vision-model")

    settings = load_ocr_settings()

    assert settings == OCRSettings(
        api_key="secret",
        base_url="https://example.test/v1",
        model="vision-model",
    )


def test_build_ocr_render_path_uses_required_filename(tmp_path):
    path = build_ocr_render_path("SRC-014", 7, tmp_root=tmp_path)

    assert path == tmp_path / "ocr-renders" / "SRC-014-p7.png"
    assert relative_to_tmp(path, tmp_path) == "ocr-renders/SRC-014-p7.png"


def test_transcribe_image_uses_chat_completions_payload(tmp_path):
    image_path = tmp_path / "page.png"
    image_path.write_bytes(b"png-bytes")
    completions = FakeCompletions()
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    engine = OpenAICompatibleOCR(
        OCRSettings(
            api_key="secret",
            base_url="https://example.test/v1",
            model="vision-model",
        ),
        client=client,
    )

    text = engine.transcribe_image(image_path)

    assert text == "OCR文字"
    payload = completions.calls[0]
    assert payload["model"] == "vision-model"
    assert payload["temperature"] == 0
    assert payload["messages"][0]["role"] == "user"
    assert payload["messages"][0]["content"][0]["type"] == "text"
    assert "Transcribe" in payload["messages"][0]["content"][0]["text"]
    assert payload["messages"][0]["content"][1]["type"] == "image_url"
    assert payload["messages"][0]["content"][1]["image_url"]["url"].startswith(
        "data:image/png;base64,"
    )
