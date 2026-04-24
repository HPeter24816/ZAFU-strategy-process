from __future__ import annotations

from pathlib import Path

import fitz


def render_page_png(pdf_path: Path, page_number: int, output_path: Path, dpi: int = 220) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    document = fitz.open(pdf_path)
    try:
        page = document[page_number - 1]
        matrix = fitz.Matrix(dpi / 72, dpi / 72)
        pixmap = page.get_pixmap(matrix=matrix, alpha=False)
        pixmap.save(output_path)
    finally:
        document.close()
    return output_path
