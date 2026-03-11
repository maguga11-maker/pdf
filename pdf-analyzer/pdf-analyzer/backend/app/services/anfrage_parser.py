"""
Regelbasierte Extraktion von Anfrageposition aus deutschen technischen Anfrage-PDFs.
"""
import re
import logging
from typing import List, Optional, Dict, Any

from app.models.schemas import AnfragePosition

logger = logging.getLogger(__name__)

# Zeichnungsnummer-Muster: z.B. 58-1517-3001, 58-1885-3A05, 58-1517-3001_03
DRAWING_NUMBER_PATTERN = re.compile(
    r'\b(\d{2,3}[-_]\d{3,6}[-_][A-Z0-9]{2,6}(?:[-_]\d{2,4})?)\b',
    re.IGNORECASE
)

# Mengen-Muster
QUANTITY_PATTERN = re.compile(
    r'\b(\d+(?:[.,]\d+)?)\s*(?:Stk\.?|Stück|Stk|pcs?\.?|EA|St\.?)?\b',
    re.IGNORECASE
)

# Liefertermin-Muster (deutsches Format)
DATE_PATTERN = re.compile(
    r'\b(\d{1,2}[./]\d{1,2}[./]\d{2,4}|\d{4}-\d{2}-\d{2}|'
    r'(?:KW|CW)\s*\d{1,2}[/\s]\d{2,4}|'
    r'\d{1,2}\.\s*(?:Jan|Feb|Mär|Apr|Mai|Jun|Jul|Aug|Sep|Okt|Nov|Dez)\w*\.?\s*\d{2,4})\b',
    re.IGNORECASE
)

# Positions-Muster
POSITION_PATTERN = re.compile(
    r'(?:^|\b)(?:Pos\.?|Position|Nr\.?)\s*:?\s*(\d+(?:\.\d+)?)',
    re.IGNORECASE | re.MULTILINE
)

# Tabellen-Trennzeichen für strukturierte PDFs
TABLE_SEPARATOR = re.compile(r'\s*\|\s*')


def parse_anfrage(text: str, ocr_used: bool) -> List[AnfragePosition]:
    """
    Haupt-Parsing-Funktion für Anfrage-PDFs.
    Versucht zuerst strukturierte Tabellenextraktion, dann Volltext-Extraktion.
    """
    positions = []

    # Versuche tabellarische Extraktion
    positions = _extract_from_table(text)

    if not positions:
        # Fallback: zeilenbasierte Extraktion
        positions = _extract_from_lines(text)

    if not positions:
        # Letzter Fallback: Volltext-Extraktion als eine Position
        positions = _extract_single_block(text)

    logger.info(f"Anfrage-Parsing: {len(positions)} Positionen gefunden.")
    return positions


def _extract_from_table(text: str) -> List[AnfragePosition]:
    """Versucht tabellarische Struktur zu erkennen (pipe-separated oder spaltenbasiert)."""
    positions = []
    lines = text.split('\n')

    # Suche nach Header-Zeile
    header_idx = None
    header_map = {}

    header_keywords = {
        'position': ['pos', 'position', 'nr', 'lfd'],
        'zeichnungsnummer': ['zeichnung', 'zeichnr', 'zng', 'dwg', 'draw'],
        'artikelbezeichnung': ['bezeichnung', 'artikel', 'benennung', 'description', 'name', 'beschreibung'],
        'menge': ['menge', 'qty', 'anzahl', 'stk', 'stück'],
        'liefertermin': ['termin', 'liefertermin', 'datum', 'delivery', 'lieferdatum', 'kw'],
    }

    for i, line in enumerate(lines):
        line_lower = line.lower()
        found_headers = {}
        for field, keywords in header_keywords.items():
            for kw in keywords:
                if kw in line_lower:
                    # Finde Position im String
                    idx = line_lower.find(kw)
                    found_headers[field] = idx
                    break

        if len(found_headers) >= 2:
            header_idx = i
            header_map = found_headers
            break

    if header_idx is None or not header_map:
        return []

    # Extrahiere Datenzeilen nach Header
    for line in lines[header_idx + 1:]:
        line = line.strip()
        if not line or len(line) < 5:
            continue

        # Überspringe Trennlinien
        if re.match(r'^[-=_\s]+$', line):
            continue

        pos = _extract_row_by_columns(line, header_map, lines[header_idx])
        if pos and any(v for v in pos.dict().values() if v):
            positions.append(pos)

    return positions


def _extract_row_by_columns(data_line: str, header_map: Dict[str, int], header_line: str) -> Optional[AnfragePosition]:
    """Extrahiert Daten aus einer Zeile basierend auf Spaltenposition."""
    result = {}

    # Sortiere Header nach Position
    sorted_fields = sorted(header_map.items(), key=lambda x: x[1])

    # Bestimme Spaltenbreiten
    col_ranges = []
    for i, (field, start) in enumerate(sorted_fields):
        end = sorted_fields[i + 1][1] if i + 1 < len(sorted_fields) else len(data_line) + 200
        col_ranges.append((field, start, end))

    for field, start, end in col_ranges:
        if start < len(data_line):
            value = data_line[start:min(end, len(data_line))].strip()
            if value:
                result[field] = _clean_value(field, value)

    if not result:
        return None

    return AnfragePosition(**{k: v for k, v in result.items() if v})


def _extract_from_lines(text: str) -> List[AnfragePosition]:
    """Zeilenbasierte Extraktion: sucht Muster pro Zeile."""
    positions = []
    lines = text.split('\n')

    current_pos = {}
    pos_number = 0

    for line in lines:
        line = line.strip()
        if not line:
            if current_pos:
                positions.append(_dict_to_position(current_pos))
                current_pos = {}
            continue

        # Position erkennen
        pos_match = POSITION_PATTERN.search(line)
        if pos_match:
            if current_pos:
                positions.append(_dict_to_position(current_pos))
            current_pos = {'position': pos_match.group(1)}
            # Rest der Zeile nach Position analysieren
            remainder = line[pos_match.end():].strip()
            _enrich_from_text(current_pos, remainder)
            continue

        if current_pos:
            _enrich_from_text(current_pos, line)

    if current_pos:
        positions.append(_dict_to_position(current_pos))

    return [p for p in positions if p.zeichnungsnummer or p.artikelbezeichnung]


def _extract_single_block(text: str) -> List[AnfragePosition]:
    """Extrahiert eine einzelne Position aus dem Gesamttext."""
    pos = AnfragePosition()

    drawing_matches = DRAWING_NUMBER_PATTERN.findall(text)
    if drawing_matches:
        pos.zeichnungsnummer = drawing_matches[0].upper()

    date_matches = DATE_PATTERN.findall(text)
    if date_matches:
        pos.liefertermin = date_matches[0]

    qty_matches = QUANTITY_PATTERN.findall(text)
    if qty_matches:
        pos.menge = qty_matches[0]

    # Bezeichnung: erster sinnvoller Satz/Phrase
    lines = [l.strip() for l in text.split('\n') if l.strip() and len(l.strip()) > 5]
    if lines:
        pos.artikelbezeichnung = lines[0][:100]

    if pos.zeichnungsnummer:
        pos.position = "1"
        return [pos]
    return []


def _enrich_from_text(data: dict, text: str):
    """Ergänzt dict mit erkannten Werten aus Text."""
    if 'zeichnungsnummer' not in data:
        drawing_matches = DRAWING_NUMBER_PATTERN.findall(text)
        if drawing_matches:
            data['zeichnungsnummer'] = drawing_matches[0].upper()

    if 'liefertermin' not in data:
        date_matches = DATE_PATTERN.findall(text)
        if date_matches:
            data['liefertermin'] = date_matches[-1] if isinstance(date_matches[-1], str) else date_matches[-1][0]

    if 'menge' not in data:
        qty_match = re.search(r'\b(\d+(?:[.,]\d+)?)\s*(?:Stk\.?|Stück|pcs?\.?|EA|St\.?)\b', text, re.IGNORECASE)
        if qty_match:
            data['menge'] = qty_match.group(1)

    if 'artikelbezeichnung' not in data and text and not DRAWING_NUMBER_PATTERN.search(text):
        # Nur wenn kein Zeichnungsnummer-Text
        if len(text) > 3 and not re.match(r'^[\d\s\-_.]+$', text):
            data['artikelbezeichnung'] = text[:150].strip()


def _dict_to_position(data: dict) -> AnfragePosition:
    return AnfragePosition(
        position=data.get('position'),
        zeichnungsnummer=data.get('zeichnungsnummer'),
        artikelbezeichnung=data.get('artikelbezeichnung'),
        menge=data.get('menge'),
        liefertermin=data.get('liefertermin'),
    )


def _clean_value(field: str, value: str) -> Optional[str]:
    """Bereinigt extrahierten Wert je nach Feldtyp."""
    value = value.strip().strip('|').strip()
    if not value or value in ['-', '—', 'n/a', 'N/A']:
        return None

    if field == 'zeichnungsnummer':
        matches = DRAWING_NUMBER_PATTERN.findall(value)
        return matches[0].upper() if matches else (value[:30] if value else None)

    if field == 'menge':
        qty_match = re.search(r'\d+(?:[.,]\d+)?', value)
        return qty_match.group() if qty_match else None

    if field == 'liefertermin':
        date_match = DATE_PATTERN.search(value)
        if date_match:
            matched = date_match.group()
            return matched if isinstance(matched, str) else matched[0]
        return value[:20] if value else None

    return value[:200] if value else None
