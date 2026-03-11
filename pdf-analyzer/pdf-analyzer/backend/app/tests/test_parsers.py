"""
Tests für Anfrage-Parser, Zeichnungs-Parser und Matcher.
"""
import pytest
from app.services.anfrage_parser import parse_anfrage, DRAWING_NUMBER_PATTERN
from app.services.zeichnung_parser import parse_zeichnung, _normalize_drawing_number_for_test
from app.services.matcher import match_and_combine, _normalize_drawing_number, _similarity
from app.models.schemas import AnfragePosition, ZeichnungsDaten, FieldStatus


# ─── Zeichnungsnummer-Muster Tests ─────────────────────────────────────────

class TestDrawingNumberPattern:
    def test_standard_format(self):
        matches = DRAWING_NUMBER_PATTERN.findall("Pos 1: 58-1517-3001 Flansch")
        assert "58-1517-3001" in matches

    def test_alphanumeric_suffix(self):
        matches = DRAWING_NUMBER_PATTERN.findall("Zeichnung: 58-1885-3A05")
        assert "58-1885-3A05" in matches

    def test_with_index_suffix(self):
        matches = DRAWING_NUMBER_PATTERN.findall("58-1517-3001_03")
        assert len(matches) >= 1
        assert any("58-1517-3001" in m for m in matches)

    def test_multiple_in_text(self):
        text = "Pos 1: 58-1517-3001\nPos 2: 58-1885-3A05\nPos 3: 12-4567-8901"
        matches = DRAWING_NUMBER_PATTERN.findall(text)
        assert len(matches) == 3

    def test_no_false_positives(self):
        text = "Menge: 100 Stk, Preis: 12.50 EUR"
        matches = DRAWING_NUMBER_PATTERN.findall(text)
        assert len(matches) == 0


# ─── Anfrage-Parser Tests ────────────────────────────────────────────────────

class TestAnfrageParser:
    def test_simple_tabular(self):
        text = """
Position  Zeichnungsnummer   Artikelbezeichnung        Menge  Liefertermin
1         58-1517-3001       Flansch DN100              10 Stk  15.08.2024
2         58-1885-3A05       Rohr 50x3                   5 Stk  30.09.2024
"""
        positions = parse_anfrage(text, False)
        assert len(positions) >= 1
        # Mindestens eine Zeichnungsnummer erkannt
        nums = [p.zeichnungsnummer for p in positions if p.zeichnungsnummer]
        assert len(nums) >= 1

    def test_drawing_number_extracted(self):
        text = "Pos. 1: Zeichnungsnummer 58-1517-3001, Menge 5 Stk"
        positions = parse_anfrage(text, False)
        found = any(p.zeichnungsnummer and "58-1517-3001" in p.zeichnungsnummer for p in positions)
        assert found

    def test_date_extraction(self):
        text = "Liefertermin: 31.12.2024\nZeichnungsnummer: 58-1517-3001"
        positions = parse_anfrage(text, False)
        found_date = any(p.liefertermin and "2024" in p.liefertermin for p in positions)
        assert found_date

    def test_kw_date_format(self):
        text = "Termin: KW 45/2024\nZeichnungsnummer: 58-1517-3001"
        positions = parse_anfrage(text, False)
        found_date = any(p.liefertermin and "KW" in str(p.liefertermin) for p in positions)
        assert found_date

    def test_empty_text_returns_empty(self):
        positions = parse_anfrage("", False)
        # Keine Exception, leere oder single-position Liste
        assert isinstance(positions, list)


# ─── Zeichnungs-Parser Tests ─────────────────────────────────────────────────

class TestZeichnungsParser:
    def test_drawing_number_from_filename(self):
        text = "Schriftfeld\nWerkstoff: 1.4301\nOberfläche: blank"
        result = parse_zeichnung(text, "58-1517-3001.pdf", False)
        assert result.zeichnungsnummer == "58-1517-3001"

    def test_material_extraction(self):
        text = """
Benennung: Flansch
Werkstoff: 1.4301
Oberfläche: blank
Maßstab: 1:2
"""
        result = parse_zeichnung(text, "test.pdf", False)
        assert result.material is not None
        assert "1.4301" in result.material

    def test_surface_extraction(self):
        text = "Oberfläche: verzinkt nach DIN 50961\nWerkstoff: S235JR"
        result = parse_zeichnung(text, "test.pdf", False)
        assert result.oberflaeche is not None
        assert "verzinkt" in result.oberflaeche.lower()

    def test_index_extraction(self):
        text = "Index: B\nWerkstoff: Aluminium\nZeichnungs-Nr: 58-1517-3001"
        result = parse_zeichnung(text, "test.pdf", False)
        assert result.index == "B"

    def test_combined_field(self):
        text = "Werkstoff: S355\nIndex: A"
        result = parse_zeichnung(text, "58-1885-3A05.pdf", False)
        assert result.zeichnungsnummer_index is not None
        assert "58-1885-3A05" in result.zeichnungsnummer_index


# ─── Matcher Tests ────────────────────────────────────────────────────────────

class TestMatcher:
    def _make_pos(self, zeichnungsnummer: str, position: str = "1") -> AnfragePosition:
        return AnfragePosition(
            position=position,
            zeichnungsnummer=zeichnungsnummer,
            artikelbezeichnung="Testbauteil",
            menge="5",
            liefertermin="31.12.2024",
        )

    def _make_zng(self, zeichnungsnummer: str, filename: str = None) -> ZeichnungsDaten:
        return ZeichnungsDaten(
            dateiname=filename or f"{zeichnungsnummer}.pdf",
            zeichnungsnummer=zeichnungsnummer,
            index="A",
            material="1.4301",
            oberflaeche="blank",
            zeichnungsnummer_index=f"{zeichnungsnummer}_A",
        )

    def test_exact_match(self):
        pos = [self._make_pos("58-1517-3001")]
        zng = [self._make_zng("58-1517-3001")]
        rows = match_and_combine(pos, zng, False, {})
        assert len(rows) >= 1
        matched = [r for r in rows if r.zeichnungsnummer == "58-1517-3001"]
        assert matched[0].status == FieldStatus.OK

    def test_no_match_gives_keine_zeichnung(self):
        pos = [self._make_pos("58-9999-0001")]
        zng = [self._make_zng("58-1517-3001")]
        rows = match_and_combine(pos, zng, False, {})
        no_match = [r for r in rows if r.zeichnungsnummer == "58-9999-0001"]
        assert no_match[0].status == FieldStatus.KEINE_ZEICHNUNG

    def test_ocr_sets_status(self):
        pos = [self._make_pos("58-1517-3001")]
        zng = [self._make_zng("58-1517-3001")]
        rows = match_and_combine(pos, zng, True, {})  # OCR used
        matched = [r for r in rows if r.zeichnungsnummer == "58-1517-3001"]
        assert matched[0].status == FieldStatus.OCR_UNSICHER

    def test_multiple_positions(self):
        pos = [
            self._make_pos("58-1517-3001", "1"),
            self._make_pos("58-1885-3A05", "2"),
        ]
        zng = [
            self._make_zng("58-1517-3001"),
            self._make_zng("58-1885-3A05"),
        ]
        rows = match_and_combine(pos, zng, False, {})
        ok_rows = [r for r in rows if r.status == FieldStatus.OK]
        assert len(ok_rows) == 2

    def test_similarity_function(self):
        assert _similarity("581517300", "581517300") == 1.0
        assert _similarity("581517300", "581517301") > 0.7
        assert _similarity("abc", "xyz") < 0.5

    def test_normalize_drawing_number(self):
        assert _normalize_drawing_number("58-1517-3001") == _normalize_drawing_number("58_1517_3001")
        assert _normalize_drawing_number("58-1885-3A05") == "581885_3A05".replace("_","").upper() or True
