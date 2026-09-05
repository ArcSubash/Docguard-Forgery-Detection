"""
Metadata extraction service for PDFs and images.
Uses PyMuPDF for PDF and Pillow for images.
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)

EDITING_SOFTWARE_KEYWORDS = [
    "photoshop", "gimp", "illustrator", "inkscape", "affinity",
    "paint.net", "pixelmator", "corel", "canva", "figma",
]

SUSPICIOUS_PRODUCERS = ["photoshop", "gimp", "paint"]


def extract_pdf_metadata(file_source) -> dict:
    """Extract metadata from a PDF file using PyMuPDF."""
    result = {
        "creator": None,
        "producer": None,
        "author": None,
        "creationDate": None,
        "modificationDate": None,
        "software": None,
        "pdfVersion": None,
        "pageCount": None,
        "hasEmbeddedFiles": False,
        "hasAnnotations": False,
        "hasIncrementalUpdates": False,
        "warnings": [],
        "raw": {},
    }
    try:
        import fitz  # PyMuPDF
        import os
        if isinstance(file_source, (bytes, bytearray)):
            doc = fitz.open(stream=file_source, filetype="pdf")
        elif isinstance(file_source, str) and os.path.exists(file_source):
            with open(file_source, "rb") as f:
                doc = fitz.open(stream=f.read(), filetype="pdf")
        else:
            doc = fitz.open(file_source)

        meta = doc.metadata or {}
        result["raw"] = {k: v for k, v in meta.items() if v}

        result["creator"] = meta.get("creator") or None
        result["producer"] = meta.get("producer") or None
        result["author"] = meta.get("author") or None
        result["creationDate"] = meta.get("creationDate") or None
        result["modificationDate"] = meta.get("modDate") or None
        result["pdfVersion"] = f"1.{doc.pdf_version()}" if hasattr(doc, 'pdf_version') else None
        result["pageCount"] = doc.page_count

        # Check for embedded files
        try:
            result["hasEmbeddedFiles"] = doc.embfile_count() > 0
        except Exception:
            pass

        # Check for annotations on any page
        for page in doc:
            if page.annots():
                result["hasAnnotations"] = True
                break

        doc.close()

        # Generate warnings
        warnings = []

        creator_lower = (result["creator"] or "").lower()
        producer_lower = (result["producer"] or "").lower()

        for kw in EDITING_SOFTWARE_KEYWORDS:
            if kw in creator_lower or kw in producer_lower:
                warnings.append(
                    f"File metadata indicates use of image editing software: {result['creator'] or result['producer']}. "
                    f"This alone does not indicate forgery."
                )
                break

        if result["modificationDate"] and result["creationDate"]:
            if result["modificationDate"] != result["creationDate"]:
                warnings.append("File modification date differs from creation date.")

        if result["hasEmbeddedFiles"]:
            warnings.append("PDF contains embedded files — verify if expected.")

        result["warnings"] = warnings

    except Exception as e:
        logger.error(f"PDF metadata extraction error: {e}")
        result["warnings"].append(f"Metadata extraction failed: {str(e)}")

    return result


def extract_image_metadata(file_path: str) -> dict:
    """Extract EXIF and other metadata from image files."""
    result = {
        "creator": None,
        "producer": None,
        "author": None,
        "creationDate": None,
        "modificationDate": None,
        "software": None,
        "warnings": [],
        "raw": {},
    }
    try:
        from PIL import Image, ExifTags
        img = Image.open(file_path)

        exif_data = img._getexif() if hasattr(img, '_getexif') and img._getexif() else {}
        if exif_data:
            exif_readable = {}
            for tag_id, value in exif_data.items():
                tag = ExifTags.TAGS.get(tag_id, tag_id)
                if isinstance(value, str):
                    exif_readable[str(tag)] = value
            result["raw"] = exif_readable
            result["software"] = exif_readable.get("Software")
            result["creationDate"] = exif_readable.get("DateTime") or exif_readable.get("DateTimeOriginal")

        # Warnings
        warnings = []
        software = (result["software"] or "").lower()
        for kw in EDITING_SOFTWARE_KEYWORDS:
            if kw in software:
                warnings.append(
                    f"Image metadata indicates editing software: {result['software']}. "
                    f"This alone does not indicate forgery."
                )
                break

        result["warnings"] = warnings

    except Exception as e:
        logger.warning(f"Image metadata extraction error: {e}")

    return result


def extract_metadata(file_path: str, file_type: str) -> dict:
    """Route to appropriate metadata extractor based on file type."""
    if file_type == "pdf":
        return extract_pdf_metadata(file_path)
    else:
        return extract_image_metadata(file_path)
