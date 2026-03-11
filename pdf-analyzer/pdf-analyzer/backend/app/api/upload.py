import uuid
import logging
from typing import List
from fastapi import APIRouter, UploadFile, File, HTTPException

from app.models.schemas import AnalysisResult
from app.services.pdf_extractor import extract_text_from_pdf
from app.services.anfrage_parser import parse_anfrage
from app.services.zeichnung_parser import parse_zeichnung
from app.services.matcher import match_and_combine
from app.core.session_store import save_result

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/analyze", response_model=AnalysisResult)
async def analyze_pdfs(
    anfrage: UploadFile = File(..., description="Anfrage-PDF"),
    zeichnungen: List[UploadFile] = File(..., description="Zeichnungs-PDFs"),
):
    """
    Analysiert eine Anfrage-PDF und mehrere Zeichnungs-PDFs.
    Extrahiert Daten und matcht Positionen mit Zeichnungen.
    """
    session_id = str(uuid.uuid4())
    warnings = []

    # --- Anfrage verarbeiten ---
    if not anfrage.filename.lower().endswith('.pdf'):
        raise HTTPException(400, "Anfrage muss eine PDF-Datei sein.")

    anfrage_bytes = await anfrage.read()
    anfrage_text, ocr_used_anfrage = extract_text_from_pdf(anfrage_bytes)

    if not anfrage_text.strip():
        raise HTTPException(422, "Konnte keinen Text aus der Anfrage-PDF extrahieren.")

    if ocr_used_anfrage:
        warnings.append("Anfrage-PDF: OCR wurde verwendet (Bildbasiertes PDF).")

    anfrage_positionen = parse_anfrage(anfrage_text, ocr_used_anfrage)

    if not anfrage_positionen:
        warnings.append("Keine Positionen in der Anfrage gefunden. Bitte Extraktion manuell prüfen.")
        # Erstelle eine leere Position als Platzhalter
        from app.models.schemas import AnfragePosition
        anfrage_positionen = [AnfragePosition()]

    # --- Zeichnungen verarbeiten ---
    zeichnungs_daten = []
    ocr_used_map = {}

    for zng_file in zeichnungen:
        if not zng_file.filename.lower().endswith('.pdf'):
            warnings.append(f"Datei '{zng_file.filename}' ist keine PDF, wird übersprungen.")
            continue

        try:
            zng_bytes = await zng_file.read()
            zng_text, ocr_used = extract_text_from_pdf(zng_bytes)
            ocr_used_map[zng_file.filename] = ocr_used

            if ocr_used:
                warnings.append(f"Zeichnung '{zng_file.filename}': OCR verwendet.")

            zng_data = parse_zeichnung(zng_text, zng_file.filename, ocr_used)
            zeichnungs_daten.append(zng_data)

        except Exception as e:
            logger.error(f"Fehler bei Zeichnung '{zng_file.filename}': {e}")
            warnings.append(f"Fehler bei '{zng_file.filename}': {str(e)}")

    # --- Matching ---
    combined_rows = match_and_combine(
        anfrage_positionen,
        zeichnungs_daten,
        ocr_used_anfrage,
        ocr_used_map,
    )

    result = AnalysisResult(
        session_id=session_id,
        anfrage_positionen=anfrage_positionen,
        zeichnungen=zeichnungs_daten,
        combined_rows=combined_rows,
        warnings=warnings,
    )

    save_result(session_id, result)
    return result
