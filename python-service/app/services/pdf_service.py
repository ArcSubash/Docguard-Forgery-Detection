"""
PDF document processing — renders pages to images for analysis.
"""
import logging
import tempfile
import os
from typing import Optional
import numpy as np

logger = logging.getLogger(__name__)


def pdf_to_images(pdf_source, dpi: int = 150) -> list[np.ndarray]:
    """
    Render PDF pages to numpy images using PyMuPDF.
    Accepts a filepath (str) or raw bytes/bytearray.
    Returns list of BGR numpy arrays (one per page).
    """
    images = []
    try:
        import fitz  # PyMuPDF
        import cv2

        if isinstance(pdf_source, (bytes, bytearray)):
            doc = fitz.open(stream=pdf_source, filetype="pdf")
        elif isinstance(pdf_source, str) and os.path.exists(pdf_source):
            try:
                with open(pdf_source, "rb") as f:
                    pdf_bytes = f.read()
                doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            except Exception:
                doc = fitz.open(pdf_source)
        else:
            doc = fitz.open(pdf_source)

        zoom = dpi / 72  # 72 is base DPI
        matrix = fitz.Matrix(zoom, zoom)

        for page_num in range(min(doc.page_count, 5)):  # Max 5 pages
            page = doc[page_num]
            pix = page.get_pixmap(matrix=matrix, colorspace=fitz.csRGB)

            # Convert to numpy array
            img_array = np.frombuffer(pix.samples, dtype=np.uint8)
            img_array = img_array.reshape(pix.height, pix.width, pix.n)

            if pix.n == 4:  # RGBA
                img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGBA2BGR)
            elif pix.n == 3:  # RGB
                img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
            else:
                img_bgr = img_array

            images.append(img_bgr)

        doc.close()
    except Exception as e:
        logger.error(f"PDF to image conversion error: {e}", exc_info=True)
        raise e

    return images


def get_first_page_image(pdf_source) -> Optional[np.ndarray]:
    """Get first page of PDF as image."""
    images = pdf_to_images(pdf_source)
    return images[0] if images else None


def save_image_to_temp(image: np.ndarray, suffix: str = ".png") -> str:
    """Save a numpy image to a temp file safely and return path."""
    import cv2
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    success, encoded = cv2.imencode(suffix, image)
    if success:
        with open(path, "wb") as f:
            f.write(encoded.tobytes())
    else:
        cv2.imwrite(path, image)
    return path
