"""
Matching zwischen Anfrageposition und Zeichnungen.
Regelbasiert, deterministisch.
"""
import re
import uuid
import logging
from typing import List, Optional, Tuple

from app.models.schemas import (
    AnfragePosition, ZeichnungsDaten, CombinedRow, FieldStatus
)

logger = logging.getLogger(__name__)

DRAWING_NUMBER_PATTERN = re.compile(
    r'\b(\d{2,3}[-_]\d{3,6}[-_][A-Z0-9]{2,6}(?:[-_]\d{2,4})?)\b',
    re.IGNORECASE
)


def match_and_combine(
    positionen: List[AnfragePosition],
    zeichnungen: List[ZeichnungsDaten],
    ocr_used_anfrage: bool,
    ocr_used_zeichnungen: dict,
) -> List[CombinedRow]:
    """
    Matcht Anfrageposition mit Zeichnungen und erstellt kombinierte Zeilen.
    """
    rows = []

    for pos in positionen:
        matched_drawings = _find_matching_drawings(pos, zeichnungen)
        row = _build_row(pos, matched_drawings, ocr_used_anfrage, ocr_used_zeichnungen)
        rows.append(row)

    # Zeichnungen ohne Match als Warnzeilen hinzufügen
    matched_filenames = {r.zeichnung_dateiname for r in rows if r.zeichnung_dateiname}
    for zeichnung in zeichnungen:
        if zeichnung.dateiname not in matched_filenames:
            row = _build_unmatched_drawing_row(zeichnung, ocr_used_zeichnungen)
            rows.append(row)

    return rows


def _normalize_drawing_number(num: str) -> str:
    """Normalisiert Zeichnungsnummer für Vergleich."""
    if not num:
        return ""
    # Alles außer alphanumerisch entfernen, uppercase
    normalized = re.sub(r'[-_\s]', '', num.upper())
    return normalized


def _extract_base_number(num: str) -> str:
    """Extrahiert Basisnummer ohne Index-Suffix."""
    if not num:
        return ""
    # Entferne letzten Teil nach letztem Trenner wenn er ein Index sein könnte
    parts = re.split(r'[-_]', num.upper())
    if len(parts) > 2 and re.match(r'^[A-Z]?\d{0,2}$', parts[-1]):
        return '-'.join(parts[:-1])
    return num.upper()


def _find_matching_drawings(
    pos: AnfragePosition,
    zeichnungen: List[ZeichnungsDaten]
) -> List[Tuple[ZeichnungsDaten, float, str]]:
    """
    Sucht passende Zeichnungen für eine Anfrageposition.
    Gibt Liste von (Zeichnung, Confidence, Grund) zurück.
    """
    if not pos.zeichnungsnummer:
        return []

    matches = []
    search_num = pos.zeichnungsnummer.upper()
    search_norm = _normalize_drawing_number(search_num)
    search_base = _extract_base_number(search_num)

    for zeichnung in zeichnungen:
        if not zeichnung.zeichnungsnummer:
            continue

        zng_num = zeichnung.zeichnungsnummer.upper()
        zng_norm = _normalize_drawing_number(zng_num)
        zng_base = _extract_base_number(zng_num)

        confidence = 0.0
        reason = ""

        # Exakter Match
        if search_norm == zng_norm:
            confidence = 1.0
            reason = "Exakter Match"

        # Basisnummer Match (ohne Index)
        elif search_base == zng_base:
            confidence = 0.85
            reason = "Basisnummer Match (Index ignoriert)"

        # Einer enthält den anderen
        elif search_norm in zng_norm or zng_norm in search_norm:
            confidence = 0.75
            reason = "Teilstring Match"

        # Levenshtein-Ähnlichkeit für Tippfehler
        else:
            sim = _similarity(search_norm, zng_norm)
            if sim > 0.85:
                confidence = sim * 0.7  # max 0.7 für unsichere Matches
                reason = f"Ähnlichkeits-Match ({sim:.0%})"

        if confidence > 0.5:
            matches.append((zeichnung, confidence, reason))

    # Sortiere nach Confidence absteigend
    matches.sort(key=lambda x: x[1], reverse=True)
    return matches


def _build_row(
    pos: AnfragePosition,
    matches: List[Tuple[ZeichnungsDaten, float, str]],
    ocr_used_anfrage: bool,
    ocr_used_zeichnungen: dict,
) -> CombinedRow:
    """Erstellt eine CombinedRow aus Position und Matches."""
    row_id = str(uuid.uuid4())

    base = dict(
        id=row_id,
        position=pos.position,
        zeichnungsnummer=pos.zeichnungsnummer,
        artikelbezeichnung=pos.artikelbezeichnung,
        menge=pos.menge,
        liefertermin=pos.liefertermin,
    )

    if not matches:
        # Keine Zeichnung gefunden
        status = FieldStatus.KEINE_ZEICHNUNG
        notes = f"Keine Zeichnung gefunden für: {pos.zeichnungsnummer}"
        if ocr_used_anfrage:
            status = FieldStatus.OCR_UNSICHER
            notes += " (OCR verwendet)"
        return CombinedRow(
            **base,
            status=status,
            confidence=0.0,
            notes=notes,
        )

    if len(matches) > 1 and matches[0][1] < 1.0:
        # Mehrdeutiger Treffer
        best_match, best_conf, best_reason = matches[0]
        ocr_used_zng = ocr_used_zeichnungen.get(best_match.dateiname, False)

        status = FieldStatus.MEHRDEUTIG
        notes = (f"{best_reason}. Weitere Kandidaten: "
                 f"{', '.join(m[0].zeichnungsnummer or m[0].dateiname for m in matches[1:3])}")

        return CombinedRow(
            **base,
            zeichnung_dateiname=best_match.dateiname,
            zeichnung_index=best_match.index,
            material=best_match.material,
            oberflaeche=best_match.oberflaeche,
            zeichnungsnummer_index=best_match.zeichnungsnummer_index,
            status=status,
            confidence=best_conf,
            notes=notes,
        )

    # Eindeutiger bester Treffer
    best_match, best_conf, best_reason = matches[0]
    ocr_used_zng = ocr_used_zeichnungen.get(best_match.dateiname, False)

    # Status bestimmen
    missing_fields = []
    if not best_match.material:
        missing_fields.append("Material")
    if not best_match.oberflaeche:
        missing_fields.append("Oberfläche")

    if ocr_used_anfrage or ocr_used_zng:
        status = FieldStatus.OCR_UNSICHER
        notes = f"{best_reason}. OCR verwendet."
    elif missing_fields:
        status = FieldStatus.FELD_NICHT_GEFUNDEN
        notes = f"{best_reason}. Fehlende Felder: {', '.join(missing_fields)}"
    elif best_conf < 1.0:
        status = FieldStatus.MEHRDEUTIG
        notes = f"{best_reason}. Confidence: {best_conf:.0%}"
    else:
        status = FieldStatus.OK
        notes = best_reason

    return CombinedRow(
        **base,
        zeichnung_dateiname=best_match.dateiname,
        zeichnung_index=best_match.index,
        material=best_match.material,
        oberflaeche=best_match.oberflaeche,
        zeichnungsnummer_index=best_match.zeichnungsnummer_index,
        status=status,
        confidence=best_conf,
        notes=notes,
    )


def _build_unmatched_drawing_row(
    zeichnung: ZeichnungsDaten,
    ocr_used_zeichnungen: dict,
) -> CombinedRow:
    """Erstellt eine Zeile für eine Zeichnung ohne Anfrage-Match."""
    ocr_used = ocr_used_zeichnungen.get(zeichnung.dateiname, False)
    return CombinedRow(
        id=str(uuid.uuid4()),
        zeichnung_dateiname=zeichnung.dateiname,
        zeichnungsnummer=zeichnung.zeichnungsnummer,
        zeichnung_index=zeichnung.index,
        material=zeichnung.material,
        oberflaeche=zeichnung.oberflaeche,
        zeichnungsnummer_index=zeichnung.zeichnungsnummer_index,
        status=FieldStatus.OCR_UNSICHER if ocr_used else FieldStatus.KEINE_ZEICHNUNG,
        confidence=0.0,
        notes="Zeichnung ohne Anfrageposition",
    )


def _similarity(a: str, b: str) -> float:
    """Einfache Zeichenähnlichkeit (Jaccard auf Trigrammen)."""
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0

    def trigrams(s):
        return set(s[i:i+3] for i in range(len(s) - 2))

    ta, tb = trigrams(a), trigrams(b)
    if not ta or not tb:
        return 0.0
    intersection = len(ta & tb)
    union = len(ta | tb)
    return intersection / union if union > 0 else 0.0
