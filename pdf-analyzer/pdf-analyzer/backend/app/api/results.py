from fastapi import APIRouter, HTTPException
from typing import List
from pydantic import BaseModel

from app.models.schemas import CombinedRow, AnalysisResult
from app.core.session_store import get_result, save_result

router = APIRouter()


class UpdateRowRequest(BaseModel):
    session_id: str
    row_id: str
    updates: dict


@router.get("/{session_id}", response_model=AnalysisResult)
def get_results(session_id: str):
    result = get_result(session_id)
    if not result:
        raise HTTPException(404, f"Session '{session_id}' nicht gefunden.")
    return result


@router.patch("/row")
def update_row(req: UpdateRowRequest):
    """Ermöglicht manuelle Bearbeitung einer Zeile."""
    result = get_result(req.session_id)
    if not result:
        raise HTTPException(404, f"Session '{req.session_id}' nicht gefunden.")

    for i, row in enumerate(result.combined_rows):
        if row.id == req.row_id:
            row_dict = row.dict()
            row_dict.update(req.updates)
            result.combined_rows[i] = CombinedRow(**row_dict)
            save_result(req.session_id, result)
            return {"ok": True, "row": result.combined_rows[i]}

    raise HTTPException(404, f"Zeile '{req.row_id}' nicht gefunden.")


@router.patch("/rows/batch")
def update_rows_batch(session_id: str, rows: List[CombinedRow]):
    """Aktualisiert mehrere Zeilen auf einmal."""
    result = get_result(session_id)
    if not result:
        raise HTTPException(404, f"Session '{session_id}' nicht gefunden.")

    row_map = {r.id: r for r in rows}
    for i, row in enumerate(result.combined_rows):
        if row.id in row_map:
            result.combined_rows[i] = row_map[row.id]

    save_result(session_id, result)
    return {"ok": True, "updated": len(row_map)}
