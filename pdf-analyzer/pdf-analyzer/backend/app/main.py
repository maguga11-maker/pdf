from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import upload, export, results

app = FastAPI(
    title="PDF Analyzer API",
    description="Extraktion und Matching von Anfrage- und Zeichnungs-PDFs",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router, prefix="/api/upload", tags=["Upload"])
app.include_router(results.router, prefix="/api/results", tags=["Results"])
app.include_router(export.router, prefix="/api/export", tags=["Export"])


@app.get("/health")
def health_check():
    return {"status": "ok"}
