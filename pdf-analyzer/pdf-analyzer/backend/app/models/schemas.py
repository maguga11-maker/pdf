from pydantic import BaseModel
from typing import Optional, List
from enum import Enum


class FieldStatus(str, Enum):
    OK = "OK"
    OCR_UNSICHER = "OCR unsicher"
    FELD_NICHT_GEFUNDEN = "Feld nicht gefunden"
    KEINE_ZEICHNUNG = "keine Zeichnung gefunden"
    MEHRDEUTIG = "Mehrdeutiger Treffer"


class AnfragePosition(BaseModel):
    position: Optional[str] = None
    zeichnungsnummer: Optional[str] = None
    artikelbezeichnung: Optional[str] = None
    menge: Optional[str] = None
    liefertermin: Optional[str] = None


class ZeichnungsDaten(BaseModel):
    dateiname: str
    zeichnungsnummer: Optional[str] = None
    index: Optional[str] = None
    material: Optional[str] = None
    oberflaeche: Optional[str] = None
    zeichnungsnummer_index: Optional[str] = None


class CombinedRow(BaseModel):
    id: str
    position: Optional[str] = None
    zeichnungsnummer: Optional[str] = None
    artikelbezeichnung: Optional[str] = None
    menge: Optional[str] = None
    liefertermin: Optional[str] = None
    zeichnung_dateiname: Optional[str] = None
    zeichnung_index: Optional[str] = None
    material: Optional[str] = None
    oberflaeche: Optional[str] = None
    zeichnungsnummer_index: Optional[str] = None
    status: FieldStatus = FieldStatus.OK
    confidence: float = 1.0
    notes: Optional[str] = None


class AnalysisResult(BaseModel):
    session_id: str
    anfrage_positionen: List[AnfragePosition]
    zeichnungen: List[ZeichnungsDaten]
    combined_rows: List[CombinedRow]
    warnings: List[str] = []
