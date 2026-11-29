"""Optional OCR support for image-only article PDFs."""

from pathlib import Path

from .external import ExternalTool

OCRMY_PDF = ExternalTool(
    "OCRmyPDF and Tesseract",
    ["ocrmypdf"],
    ["--version"],
    "Install OCRmyPDF, Tesseract, and the requested Tesseract language data to OCR scanned PDFs.",
    required=False,
)


def make_searchable(source: Path, target: Path, languages: str = "eng") -> Path:
    """Create a searchable copy while preserving the original PDF's page appearance."""
    target.parent.mkdir(parents=True, exist_ok=True)
    result = OCRMY_PDF.run([
        "--skip-text", "--deskew", "--rotate-pages", "--language", languages,
        str(source), str(target),
    ], timeout=3600, cwd=target.parent)
    if result.returncode != 0 or not target.is_file():
        detail = (result.stderr or result.stdout).strip().splitlines()
        message = detail[-1] if detail else "OCRmyPDF did not produce an output file."
        raise RuntimeError(message)
    return target
