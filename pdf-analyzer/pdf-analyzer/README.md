# PDF Analyzer – Anfrage & Zeichnungsauswertung

Webbasierte Anwendung zur automatischen Extraktion und Verknüpfung von Daten aus deutschen technischen Anfrage-PDFs und Zeichnungs-PDFs.

## Funktionsumfang

### Extraktion aus Anfrage-PDFs
- Position / lfd. Nr.
- Zeichnungsnummer (inkl. Formate wie `58-1517-3001`, `58-1885-3A05`, `58-1517-3001_03`)
- Artikelbezeichnung
- Menge
- Liefertermin (deutsches Format, KW-Angaben)

### Extraktion aus Zeichnungs-PDFs (Schriftfeld)
- Zeichnungsnummer
- Index / Revision
- Werkstoff / Material
- Oberfläche / Oberflächenbehandlung
- Kombiniertes Feld `Zeichnungsnummer_Index`

### Matching & Ausgabe
- Regelbasiertes Matching zwischen Anfrageposition und Zeichnung
- Editierbare Ergebnistabelle im Browser
- Statuswerte: OK / OCR unsicher / Feld nicht gefunden / keine Zeichnung / Mehrdeutiger Treffer
- Confidence-Anzeige pro Zeile
- Export als XLSX (farbkodiert) und CSV (UTF-8 BOM, Excel-kompatibel)

---

## Technologie-Stack

| Komponente | Technologie |
|---|---|
| Frontend | Next.js 14 + TypeScript + Tailwind CSS |
| Backend | FastAPI + Python 3.11 |
| PDF-Extraktion | pdfplumber (primär) → PyMuPDF → Tesseract OCR (Fallback) |
| Export | openpyxl (XLSX), csv (CSV) |
| Container | Docker + docker-compose |

---

## Schnellstart

### Mit Docker (empfohlen)

```bash
git clone <repo>
cd pdf-analyzer
docker-compose up --build
```

Dann öffnen:
- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8000
- **API-Docs:** http://localhost:8000/docs

### Lokale Entwicklung

**Backend:**
```bash
cd backend
pip install -r requirements.txt
# Für OCR-Fallback: tesseract-ocr + tesseract-ocr-deu installieren
uvicorn app.main:app --reload --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

---

## Projektstruktur

```
pdf-analyzer/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI App
│   │   ├── api/
│   │   │   ├── upload.py            # POST /api/upload/analyze
│   │   │   ├── results.py           # GET/PATCH /api/results/
│   │   │   └── export.py            # GET /api/export/{xlsx|csv}/{session_id}
│   │   ├── core/
│   │   │   └── session_store.py     # In-Memory Session Store
│   │   ├── models/
│   │   │   └── schemas.py           # Pydantic Datenmodelle
│   │   ├── services/
│   │   │   ├── pdf_extractor.py     # Textextraktion (native + OCR)
│   │   │   ├── anfrage_parser.py    # Anfrage-Parsing (regelbasiert)
│   │   │   ├── zeichnung_parser.py  # Zeichnungs-Parsing (Schriftfeld)
│   │   │   └── matcher.py           # Matching & Statusbestimmung
│   │   └── tests/
│   │       └── test_parsers.py      # Unit Tests
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   └── index.tsx            # Hauptseite
│   │   ├── components/
│   │   │   ├── FileUpload.tsx       # Upload-Komponenten (Drag & Drop)
│   │   │   ├── ResultsTable.tsx     # Editierbare Ergebnistabelle
│   │   │   └── StatusBadge.tsx      # Farbige Status-Badges
│   │   ├── utils/
│   │   │   └── api.ts               # API-Client
│   │   └── styles/
│   │       └── globals.css
│   ├── next.config.js
│   ├── tailwind.config.js
│   └── Dockerfile
├── docker-compose.yml
└── README.md
```

---

## API-Endpunkte

| Method | Endpunkt | Beschreibung |
|---|---|---|
| POST | `/api/upload/analyze` | PDFs hochladen und analysieren |
| GET | `/api/results/{session_id}` | Ergebnis abrufen |
| PATCH | `/api/results/row` | Einzelne Zeile aktualisieren |
| GET | `/api/export/xlsx/{session_id}` | Excel-Export |
| GET | `/api/export/csv/{session_id}` | CSV-Export |
| GET | `/health` | Health-Check |

---

## Statuswerte

| Status | Bedeutung |
|---|---|
| ✓ OK | Zeichnung eindeutig gefunden, alle Felder vorhanden |
| ⚠ OCR unsicher | OCR-Fallback wurde verwendet (Confidence reduziert) |
| ✗ Feld nicht gefunden | Match OK, aber Felder wie Material/Oberfläche fehlen |
| ✗ keine Zeichnung gefunden | Keine passende Zeichnung zur Anfrageposition |
| ? Mehrdeutiger Treffer | Mehrere mögliche Zeichnungen gefunden |

---

## Matching-Logik

Das Matching ist regelbasiert und deterministisch:

1. **Exakter Match** (Confidence 100%): Normalisierte Zeichnungsnummern identisch
2. **Basisnummer Match** (85%): Übereinstimmung ohne Index-Suffix
3. **Teilstring Match** (75%): Eine Nummer enthält die andere
4. **Ähnlichkeits-Match** (≤70%): Jaccard-Ähnlichkeit auf Trigrammen >85%

Normalisierung: Trennzeichen (`-`, `_`) werden ignoriert, Groß-/Kleinschreibung wird vereinheitlicht.

---

## Tests ausführen

```bash
cd backend
pip install pytest pytest-asyncio
pytest app/tests/ -v
```

---

## Zeichnungsnummer-Formate

Unterstützte Muster (Regex):
```
\b(\d{2,3}[-_]\d{3,6}[-_][A-Z0-9]{2,6}(?:[-_]\d{2,4})?)\b
```

Beispiele:
- `58-1517-3001` – Standard
- `58-1885-3A05` – Alphanumerisches Suffix
- `58-1517-3001_03` – Mit Index-Anhang
- `100-12345-AB01` – Längere Nummern

---

## OCR-Fallback

OCR wird nur aktiviert wenn:
- Native Textextraktion < 50 Zeichen liefert
- Weniger als 20 Buchstaben erkannt werden

OCR-Bibliothek: Tesseract mit deutschen (`deu`) und englischen (`eng`) Sprachdaten.

---

## Produktionisierung (Empfehlungen)

- **Session Store**: In-Memory durch Redis oder PostgreSQL ersetzen
- **Datei-Storage**: Upload in S3/MinIO auslagern
- **Auth**: API-Key oder OAuth2 hinzufügen
- **Rate Limiting**: Für öffentliche Deployments
- **Logging**: Strukturiertes Logging (JSON) + Tracing
