"""
Einfacher In-Memory Session Store für Analyseergebnisse.
In Produktion durch Redis oder DB ersetzen.
"""
from typing import Dict, Optional
from app.models.schemas import AnalysisResult

_store: Dict[str, AnalysisResult] = {}


def save_result(session_id: str, result: AnalysisResult):
    _store[session_id] = result


def get_result(session_id: str) -> Optional[AnalysisResult]:
    return _store.get(session_id)


def delete_result(session_id: str):
    _store.pop(session_id, None)
