"""
Regelbasierte Extraktion aus technischen Zeichnungs-PDFs (Schriftfeld/Titelblock).
"""
import re
import logging
from typing import Optional, Tuple

from app.models.schemas import ZeichnungsDaten

logger = logging.getLogger(__name__)

# Zeichnungsnummer: z.B. 58-1517-3001, 58-1885-3A05, 58-1517-3001_03
DRAWING_NUMBER_PATTERN = re.compile(
    r'\b(\d{2,3}[-_]\d{3,6}[-_][A-Z0-9]{2,6}(?:[-_]\d{2,4})?)\b',
    re.IGNORECASE
)

# Index/Revision: oft einzelner Buchstabe oder Buchstabe+Zahl
INDEX_PATTERNS = [
    re.compile(r'(?:Index|Rev\.?|Revision|Änd\.?|Änderung|Ind\.?)\s*:?\s*([A-Z]\d{0,2})', re.IGNORECASE),
    re.compile(r'(?:^|\s)([A-Z]\d{0,2})\s*(?:$|\n)', re.MULTILINE),
]

# Materialangaben
MATERIAL_PATTERNS = [
    re.compile(r'(?:Werkstoff|Material|Werkstoffe|Mat\.?)\s*:?\s*([^\n\|]{3,60})', re.IGNORECASE),
    re.compile(r'(?:^|\b)((?:1\.?\d{4}|S\d{3,4}|C\d{2,3}|X\d+Cr|EN\s*\d+|DIN\s*\d+|Al\d{4}|'
               r'CuZn\d+|St\s*\d+|Niro|Edelstahl|Stahl|Aluminium|Messing|Kupfer|Titan|PA\d+|'
               r'PE-?HD|PP|POM|PTFE|GFK|CFK)[^\n\|]{0,50})\b', re.IGNORECASE),
]

# Oberfläche/Oberflächenbehandlung
SURFACE_PATTERNS = [
    re.compile(r'(?:Oberfläche|Oberflächenbehandlung|Beschichtung|Behandlung|OB\.?|Ofl\.?)\s*:?\s*([^\n\|]{2,80})', re.IGNORECASE),
    re.compile(r'(?:verzinkt|eloxiert|lackiert|pulverbeschichtet|verchromt|vernickelt|'
               r'gesandstrahlt|gebürstet|poliert|phosphatiert|KTL|Zn|Fe|Ni|Cr|'
               r'blank|roh|unbehandelt|schwarz oxidiert|brüniert|anodisiert)[^\n\|]{0,50}',
               re.IGNORECASE),
]

# Schriftfeld-Keywords
TITLEBLOCK_KEYWORDS = [
    'werkstoff', 'material', 'oberfläche', 'maßstab', 'gewicht', 'blatt',
    'gezeichnet', 'geprüft', 'freigabe', 'benennung', 'zeichnungs-nr',
    'sachnummer', 'index', 'revision', 'datum', 'norm'
]


def parse_zeichnung(text: str, dateiname: str, ocr_used: bool) -> ZeichnungsDaten:
    """
    Hauptfunktion: Extrahiert Daten aus Zeichnungs-PDF.
    """
    result = ZeichnungsDaten(dateiname=dateiname)

    # Priorität: Schriftfeld-Bereich (oft am Ende des Textes)
    titleblock_text = _extract_titleblock_area(text)

    # Zeichnungsnummer
    result.zeichnungsnummer = _extract_drawing_number(titleblock_text, text, dateiname)

    # Index/Revision
    result.index = _extract_index(titleblock_text, text)

    # Material
    result.material = _extract_material(titleblock_text, text)

    # Oberfläche
    result.oberflaeche = _extract_surface(titleblock_text, text)

    # Kombiniertes Feld
    if result.zeichnungsnummer:
        if result.index:
            result.zeichnungsnummer_index = f"{result.zeichnungsnummer}_{result.index}"
        else:
            result.zeichnungsnummer_index = result.zeichnungsnummer

    logger.info(f"Zeichnung '{dateiname}': Nr={result.zeichnungsnummer}, "
                f"Index={result.index}, Mat={result.material}")
    return result


def _extract_titleblock_area(text: str) -> str:
    """Versucht den Schriftfeld-Bereich zu isolieren."""
    lines = text.split('\n')

    # Suche nach Schriftfeld-Keywords
    keyword_positions = []
    for i, line in enumerate(lines):
        line_lower = line.lower()
        score = sum(1 for kw in TITLEBLOCK_KEYWORDS if kw in line_lower)
        if score > 0:
            keyword_positions.append(i)

    if not keyword_positions:
        # Nimm letztes Drittel als Schriftfeld-Bereich
        start = max(0, len(lines) * 2 // 3)
        return '\n'.join(lines[start:])

    # Bereich um die meisten Keywords
    center = keyword_positions[len(keyword_positions) // 2]
    start = max(0, center - 10)
    end = min(len(lines), center + 30)
    return '\n'.join(lines[start:end])


def _extract_drawing_number(titleblock: str, full_text: str, dateiname: str) -> Optional[str]:
    """Extrahiert Zeichnungsnummer."""

    # Zuerst aus Dateiname
    fn_match = DRAWING_NUMBER_PATTERN.search(dateiname)
    if fn_match:
        return fn_match.group(1).upper()

    # Dann aus Schriftfeld
    match = DRAWING_NUMBER_PATTERN.search(titleblock)
    if match:
        return match.group(1).upper()

    # Aus Volltext (erste/häufigste Zeichnungsnummer)
    all_matches = DRAWING_NUMBER_PATTERN.findall(full_text)
    if all_matches:
        # Häufigste Zeichnungsnummer nehmen
        from collections import Counter
        counter = Counter(m.upper() for m in all_matches)
        return counter.most_common(1)[0][0]

    return None


def _extract_index(titleblock: str, full_text: str) -> Optional[str]:
    """Extrahiert Index/Revision."""
    for pattern in INDEX_PATTERNS:
        match = pattern.search(titleblock)
        if match:
            val = match.group(1).strip()
            if len(val) <= 3 and re.match(r'^[A-Z]\d{0,2}$', val, re.IGNORECASE):
                return val.upper()

    # Versuche aus Zeichnungsnummer mit Suffix
    num_match = DRAWING_NUMBER_PATTERN.search(full_text)
    if num_match:
        # Prüfe ob Suffix nach Zeichnungsnummer existiert
        end = num_match.end()
        suffix = full_text[end:end+5].strip()
        idx_match = re.match(r'[-_]?([A-Z]\d{0,2})\b', suffix, re.IGNORECASE)
        if idx_match:
            return idx_match.group(1).upper()

    return None


def _extract_material(titleblock: str, full_text: str) -> Optional[str]:
    """Extrahiert Werkstoff/Material."""
    # Explizite Label-Suche
    for text in [titleblock, full_text]:
        match = MATERIAL_PATTERNS[0].search(text)
        if match:
            val = _clean_field(match.group(1))
            if val and len(val) > 1:
                return val

    # Bekannte Materialbezeichnungen suchen
    match = MATERIAL_PATTERNS[1].search(titleblock)
    if match:
        val = _clean_field(match.group(1))
        if val:
            return val

    return None


def _extract_surface(titleblock: str, full_text: str) -> Optional[str]:
    """Extrahiert Oberflächenbehandlung."""
    # Explizite Label-Suche
    for text in [titleblock, full_text]:
        match = SURFACE_PATTERNS[0].search(text)
        if match:
            val = _clean_field(match.group(1))
            if val and len(val) > 1:
                return val

    # Bekannte Oberflächenbehandlungen
    match = SURFACE_PATTERNS[1].search(titleblock)
    if match:
        val = _clean_field(match.group())
        if val:
            return val

    return None


def _clean_field(value: str) -> Optional[str]:
    """Bereinigt extrahierten Feldwert."""
    if not value:
        return None
    value = value.strip().strip('|:.-').strip()
    value = re.sub(r'\s+', ' ', value)
    if len(value) < 2:
        return None
    return value[:100]


# Export for tests
def _normalize_drawing_number_for_test(num: str) -> str:
    import re
    return re.sub(r'[-_\s]', '', num.upper()) if num else ""
