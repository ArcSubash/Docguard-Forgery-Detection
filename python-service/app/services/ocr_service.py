"""
OCR Service using pytesseract with rule-based field extraction.
Tesseract must be installed on the system:
  Windows: https://github.com/UB-Mannheim/tesseract/wiki
  Set TESSERACT_CMD env var to point to tesseract.exe if not in PATH
"""
import re
import os
import logging
import unicodedata
from typing import Optional
import numpy as np

logger = logging.getLogger(__name__)

# Configure tesseract path if specified in env
TESSERACT_CMD = os.getenv("TESSERACT_CMD")


def get_tesseract():
    """Get configured pytesseract."""
    import pytesseract
    if TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
    return pytesseract


def extract_text_from_image(image: np.ndarray) -> dict:
    """
    Run OCR on an image and return raw text plus structured fields.
    """
    result = {
        "success": False,
        "rawText": None,
        "lines": [],
        "fields": {
            "name": None,
            "certificateId": None,
            "course": None,
            "issueDate": None,
            "institution": None,
        },
        "confidence": None,
        "error": None,
    }

    try:
        from PIL import Image
        pytesseract = get_tesseract()

        # Convert numpy array to PIL Image if needed
        if isinstance(image, np.ndarray):
            import cv2
            # Convert BGR to RGB for PIL
            if len(image.shape) == 3:
                rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            else:
                rgb = image
            pil_image = Image.fromarray(rgb)
        else:
            pil_image = image

        # Get detailed OCR output
        data = pytesseract.image_to_data(
            pil_image,
            output_type=pytesseract.Output.DICT,
            config='--psm 6'  # Assume uniform block of text
        )

        lines_map = {}
        for i, text in enumerate(data['text']):
            text = text.strip()
            if not text:
                continue
            conf = int(data['conf'][i])
            if conf < 10:  # Skip very low confidence results
                continue
            line_num = data['line_num'][i]
            if line_num not in lines_map:
                lines_map[line_num] = {"texts": [], "confs": []}
            lines_map[line_num]["texts"].append(text)
            lines_map[line_num]["confs"].append(conf)

        lines = []
        for line_num in sorted(lines_map.keys()):
            line_data = lines_map[line_num]
            line_text = " ".join(line_data["texts"])
            avg_conf = sum(line_data["confs"]) / len(line_data["confs"])
            lines.append({
                "text": line_text,
                "confidence": round(avg_conf / 100.0, 3),
            })

        if not lines:
            # Fallback: simple string extraction
            raw = pytesseract.image_to_string(pil_image, config='--psm 6')
            if raw.strip():
                for line in raw.strip().split('\n'):
                    line = line.strip()
                    if line:
                        lines.append({"text": line, "confidence": 0.5})

        if not lines:
            result["error"] = "No text found in image"
            return result

        raw_text = " ".join(l["text"] for l in lines if l["text"])
        avg_confidence = sum(l["confidence"] for l in lines) / len(lines)

        result["success"] = True
        result["rawText"] = raw_text
        result["lines"] = lines
        result["confidence"] = round(avg_confidence, 3)
        result["fields"] = extract_fields(lines)

    except Exception as e:
        logger.error(f"OCR error: {e}")
        result["error"] = f"OCR failed: {str(e)}"
        if "tesseract" in str(e).lower() or "not found" in str(e).lower():
            result["error"] = (
                "Tesseract OCR is not installed or not found. "
                "Please install Tesseract and set TESSERACT_CMD environment variable. "
                "Download: https://github.com/UB-Mannheim/tesseract/wiki"
            )

    return result


# ── Field Extraction Rules ────────────────────────────────────────────────────

NAME_LABELS = re.compile(
    r'\b(name|candidate\s+name|awarded\s+to|recipient|this\s+certifies\s+that|presented\s+to|conferred\s+upon)\b',
    re.IGNORECASE
)

ID_LABELS = re.compile(
    r'\b(certificate\s+(id|no|number)|credential\s+(id|number)|cert\.?\s*(id|no)|verification\s+id)\b',
    re.IGNORECASE
)

COURSE_LABELS = re.compile(
    r'\b(course|program|certification|training|has\s+completed|successfully\s+completed|completion\s+of)\b',
    re.IGNORECASE
)

DATE_LABELS = re.compile(
    r'\b(date|issued?|completed?|valid|expires?|awarded)\b',
    re.IGNORECASE
)

INSTITUTION_LABELS = re.compile(
    r'\b(issued?\s+by|from|provided\s+by|certifies|authorized\s+by)\b',
    re.IGNORECASE
)

DATE_PATTERN = re.compile(
    r'\b(\d{1,2}[\s/\-\.]\w{2,9}[\s/\-\.]\d{2,4}|\w{3,9}\s+\d{1,2},?\s+\d{4}|\d{4}[\-/]\d{1,2}[\-/]\d{1,2})\b'
)

CERT_ID_PATTERN = re.compile(
    r'\b([A-Z0-9]{6,}(?:[-_][A-Z0-9]+)*)\b'
)


def extract_fields(lines: list[dict]) -> dict:
    """
    Rule-based field extraction from OCR lines.
    Uses label proximity — looks for a value on the same or following line.
    """
    fields = {
        "name": None,
        "certificateId": None,
        "course": None,
        "issueDate": None,
        "institution": None,
    }

    texts = [l["text"] for l in lines]

    for i, text in enumerate(texts):
        # ── Name ──────────────────────────────────────────────
        if NAME_LABELS.search(text) and fields["name"] is None:
            after_label = re.sub(NAME_LABELS, '', text, count=1).strip(':').strip()
            if after_label and len(after_label.split()) >= 2:
                fields["name"] = after_label
            elif i + 1 < len(texts):
                candidate = texts[i + 1].strip()
                if candidate and re.match(r'^[A-Za-z\s\.\-]+$', candidate) and len(candidate) > 3:
                    fields["name"] = candidate

        # ── Certificate ID ────────────────────────────────────
        if ID_LABELS.search(text) and fields["certificateId"] is None:
            after_label = re.sub(ID_LABELS, '', text, flags=re.IGNORECASE).strip(':').strip()
            if after_label:
                id_match = CERT_ID_PATTERN.search(after_label)
                if id_match:
                    fields["certificateId"] = id_match.group(0)
            elif i + 1 < len(texts):
                id_match = CERT_ID_PATTERN.search(texts[i + 1])
                if id_match:
                    fields["certificateId"] = id_match.group(0)

        # ── Course ────────────────────────────────────────────
        if COURSE_LABELS.search(text) and fields["course"] is None:
            after_label = re.sub(COURSE_LABELS, '', text, flags=re.IGNORECASE).strip(':').strip()
            if after_label and len(after_label) > 5:
                fields["course"] = after_label
            elif i + 1 < len(texts):
                candidate = texts[i + 1].strip()
                if candidate and len(candidate) > 5:
                    fields["course"] = candidate

        # ── Date ──────────────────────────────────────────────
        if DATE_LABELS.search(text) and fields["issueDate"] is None:
            date_match = DATE_PATTERN.search(text)
            if date_match:
                fields["issueDate"] = date_match.group(0)
            elif i + 1 < len(texts):
                date_match = DATE_PATTERN.search(texts[i + 1])
                if date_match:
                    fields["issueDate"] = date_match.group(0)

        # ── Institution ───────────────────────────────────────
        if INSTITUTION_LABELS.search(text) and fields["institution"] is None:
            after_label = re.sub(INSTITUTION_LABELS, '', text, flags=re.IGNORECASE).strip(':').strip()
            if after_label and len(after_label) > 3:
                fields["institution"] = after_label
            elif i + 1 < len(texts):
                fields["institution"] = texts[i + 1].strip()

    # Final pass: find any date if not yet found
    if not fields["issueDate"]:
        for text in texts:
            date_match = DATE_PATTERN.search(text)
            if date_match:
                fields["issueDate"] = date_match.group(0)
                break

    return fields
