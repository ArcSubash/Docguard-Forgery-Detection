"""Forensics endpoint."""
import tempfile, os
from fastapi import APIRouter, UploadFile, File
from app.services.forensics_service import analyze_image_forensics
import cv2

router = APIRouter()

@router.post("/analyze")
async def forensics_analyze(file: UploadFile = File(...)):
    suffix = os.path.splitext(file.filename or "file.png")[1] or ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read())
        path = tmp.name
    try:
        return analyze_image_forensics(path)
    finally:
        try: os.unlink(path)
        except: pass
