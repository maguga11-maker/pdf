"""
PDF-Textextraktion: zuerst pdfplumber/pdfminer, OCR nur als Fallback.
"""
import io
import logging
from pathlib import Path
from typing import Tuple

logger = logging.getLogger(__name__)


def extract_text_from_pdf(pdf_bytes: bytes) -> Tuple[str, bool]:
    """
    Extrahiert Text aus PDF. Gibt (text, ocr_used) zurück.
    Versucht zuerst native Textextraktion, dann OCR als Fallback.
    """
    text, ocr_used = _try_native_extraction(pdf_bytes)

    if _text_is_sufficient(text):
        logger.info("Native PDF-Textextraktion erfolgreich.")
        return text, False

    logger.info("Native Extraktion unzureichend, versuche OCR als Fallback.")
    ocr_text = _try_ocr(pdf_bytes)
    if ocr_text and len(ocr_text.strip()) > len(text.strip()):
        return ocr_text, True

    return text, ocr_used


def _try_native_extraction(pdf_bytes: bytes) -> Tuple[str, bool]:
    """Versucht pdfplumber für Textextraktion."""
    try:
        import pdfplumber
        pages_text = []
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                # Auch Tabellen extrahieren
                tables = page.extract_tables()
                for table in tables:
                    for row in table:
                        if row:
                            row_text = " | ".join(str(cell) if cell else "" for cell in row)
                            page_text += "\n" + row_text
                pages_text.append(page_text)
        return "\n\n--- SEITE ---\n\n".join(pages_text), False
    except Exception as e:
        logger.warning(f"pdfplumber fehlgeschlagen: {e}")
        return _try_pymupdf(pdf_bytes)


def _try_pymupdf(pdf_bytes: bytes) -> Tuple[str, bool]:
    """Fallback: PyMuPDF (fitz)."""
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        pages_text = []
        for page in doc:
            pages_text.append(page.get_text())
        return "\n\n--- SEITE ---\n\n".join(pages_text), False
    except Exception as e:
        logger.warning(f"PyMuPDF fehlgeschlagen: {e}")
        return "", False


def _try_ocr(pdf_bytes: bytes) -> str:
    """OCR-Fallback mit pytesseract."""
    try:
        import fitz
        from PIL import Image
        import pytesseract

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        pages_text = []
        for page in doc:
            mat = fitz.Matrix(2.0, 2.0)  # 2x zoom für bessere OCR-Qualität
            pix = page.get_pixmap(matrix=mat)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            text = pytesseract.image_to_string(img, lang="deu+eng")
            pages_text.append(text)
        return "\n\n--- SEITE ---\n\n".join(pages_text)
    except Exception as e:
        logger.warning(f"OCR fehlgeschlagen: {e}")
        return ""


def _text_is_sufficient(text: str) -> bool:
    """Prüft ob der extrahierte Text ausreichend ist."""
    if not text or len(text.strip()) < 50:
        return False
    # Prüfe ob Text mehr als nur Sonderzeichen enthält
    alpha_chars = sum(1 for c in text if c.isalpha())
    return alpha_chars > 20
