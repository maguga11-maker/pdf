import io
import csv
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.core.session_store import get_result

router = APIRouter()

COLUMNS = [
    ("position", "Position"),
    ("zeichnungsnummer", "Zeichnungsnummer"),
    ("artikelbezeichnung", "Artikelbezeichnung"),
    ("menge", "Menge"),
    ("liefertermin", "Liefertermin"),
    ("zeichnung_dateiname", "Zeichnung Datei"),
    ("zeichnungsnummer_index", "Zeichnungsnummer_Index"),
    ("zeichnung_index", "Index"),
    ("material", "Material"),
    ("oberflaeche", "Oberfläche"),
    ("status", "Status"),
    ("confidence", "Confidence"),
    ("notes", "Hinweise"),
]


@router.get("/xlsx/{session_id}")
def export_xlsx(session_id: str):
    result = get_result(session_id)
    if not result:
        raise HTTPException(404, f"Session '{session_id}' nicht gefunden.")

    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise HTTPException(500, "openpyxl nicht installiert.")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Analyseergebnis"

    # Status-Farben
    STATUS_COLORS = {
        "OK": "C6EFCE",
        "OCR unsicher": "FFEB9C",
        "Feld nicht gefunden": "FFC7CE",
        "keine Zeichnung gefunden": "FF9999",
        "Mehrdeutiger Treffer": "FFCC99",
    }

    # Header
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    thin = Side(style="thin")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for col_idx, (field, label) in enumerate(COLUMNS, 1):
        cell = ws.cell(row=1, column=col_idx, value=label)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    ws.row_dimensions[1].height = 30

    # Daten
    for row_idx, row in enumerate(result.combined_rows, 2):
        row_data = row.dict()
        status = str(row.status.value if hasattr(row.status, 'value') else row.status)
        fill_color = STATUS_COLORS.get(status, "FFFFFF")
        row_fill = PatternFill(start_color=fill_color, end_color=fill_color, fill_type="solid")

        for col_idx, (field, _) in enumerate(COLUMNS, 1):
            value = row_data.get(field)
            if field == "confidence" and value is not None:
                value = f"{float(value):.0%}"
            elif field == "status" and hasattr(value, 'value'):
                value = value.value
            cell = ws.cell(row=row_idx, column=col_idx, value=str(value) if value is not None else "")
            cell.fill = row_fill
            cell.border = border
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    # Spaltenbreiten anpassen
    col_widths = [8, 22, 35, 10, 15, 30, 28, 8, 25, 25, 22, 12, 40]
    for i, width in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = width

    # Zweites Sheet: Warnungen
    if result.warnings:
        ws2 = wb.create_sheet("Warnungen")
        ws2.cell(row=1, column=1, value="Warnungen").font = Font(bold=True)
        for i, w in enumerate(result.warnings, 2):
            ws2.cell(row=i, column=1, value=w)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=analyseergebnis.xlsx"},
    )


@router.get("/csv/{session_id}")
def export_csv(session_id: str):
    result = get_result(session_id)
    if not result:
        raise HTTPException(404, f"Session '{session_id}' nicht gefunden.")

    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=';', quoting=csv.QUOTE_ALL)

    # Header
    writer.writerow([label for _, label in COLUMNS])

    # Daten
    for row in result.combined_rows:
        row_data = row.dict()
        csv_row = []
        for field, _ in COLUMNS:
            value = row_data.get(field)
            if field == "confidence" and value is not None:
                value = f"{float(value):.0%}"
            elif field == "status" and hasattr(value, 'value'):
                value = value.value
            csv_row.append(str(value) if value is not None else "")
        writer.writerow(csv_row)

    buf.seek(0)
    # BOM für Excel-Kompatibilität
    content = '\ufeff' + buf.getvalue()

    return StreamingResponse(
        io.BytesIO(content.encode('utf-8-sig')),
        media_type="text/csv; charset=utf-8-sig",
        headers={"Content-Disposition": "attachment; filename=analyseergebnis.csv"},
    )
