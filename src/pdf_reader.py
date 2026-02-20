import logging
from typing import List

from pdf2image import convert_from_path
import pytesseract
from pypdf import PdfReader


def _ocr_pdf_text(path: str, dpi: int = 300, lang: str = "por", max_pages: int | None = None) -> str:
    if max_pages is None:
        images = convert_from_path(path, dpi=dpi)
    else:
        images = convert_from_path(path, dpi=dpi, first_page=1, last_page=max_pages)
    parts: List[str] = []
    for image in images:
        text = pytesseract.image_to_string(image, lang=lang) or ""
        if text.strip():
            parts.append(text.strip())
    return "\n".join(parts)


def read_pdf_text(path: str, ocr_min_chars: int = 500, ocr_max_pages: int | None = None) -> str:
    reader = PdfReader(path)
    pages: List[str] = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    text = "\n".join(pages).strip()

    if len(text) >= ocr_min_chars:
        return text

    if ocr_max_pages is None:
        logging.info("Text too short (%s chars). Running Tesseract OCR (all pages)...", len(text))
    else:
        logging.info("Text too short (%s chars). Running Tesseract OCR (first %s pages)...", len(text), ocr_max_pages)
    try:
        ocr_text = _ocr_pdf_text(path, max_pages=ocr_max_pages).strip()
    except Exception as exc:
        logging.warning("OCR failed: %s", exc)
        return text

    return ocr_text if ocr_text else text
