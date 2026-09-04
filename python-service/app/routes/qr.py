"""Individual QR decode endpoint."""
import tempfile, os
from fastapi import APIRouter, UploadFile, File
from app.services.qr_service import detect_qr_from_image
import cv2

router = APIRouter()

@router.post("/decode")
async def decode_qr(file: UploadFile = File(...)):
    suffix = os.path.splitext(file.filename or "file.png")[1] or ".png"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read())
        path = tmp.name
    try:
        image = cv2.imread(path)
        if image is None:
            return {"error": "Could not read image"}
        return detect_qr_from_image(image)
    finally:
        try: os.unlink(path)
        except: pass
