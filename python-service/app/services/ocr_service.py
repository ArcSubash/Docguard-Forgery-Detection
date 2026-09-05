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
from typing import Any, Optional
import numpy as np

logger = logging.getLogger(__name__)

import shutil

# Common candidate locations for Tesseract OCR on Windows
CANDIDATE_TESSERACT_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    os.path.expandvars(r"%PROGRAMFILES%\Tesseract-OCR\tesseract.exe"),
]


def get_tesseract():
    """Get configured pytesseract with auto-detected executable path."""
    import pytesseract
    
    # 1. Check environment variable (read dynamically at call time)
    env_cmd = os.getenv("TESSERACT_CMD")
    if env_cmd and os.path.isfile(env_cmd):
        pytesseract.pytesseract.tesseract_cmd = env_cmd
        return pytesseract

    # 2. Check if tesseract is on PATH
    which_cmd = shutil.which("tesseract")
    if which_cmd:
        pytesseract.pytesseract.tesseract_cmd = which_cmd
        return pytesseract

    # 3. Check common installation paths on Windows
    for candidate in CANDIDATE_TESSERACT_PATHS:
        if candidate and os.path.isfile(candidate):
            pytesseract.pytesseract.tesseract_cmd = candidate
            return pytesseract

    if env_cmd:
        pytesseract.pytesseract.tesseract_cmd = env_cmd

    return pytesseract


def _ocr_image_with_config(pytesseract, pil_image, config_str: str) -> list[dict[str, Any]]:
    """Run Tesseract image_to_data and return properly sorted lines."""
    data = pytesseract.image_to_data(
        pil_image,
        output_type=pytesseract.Output.DICT,
        config=config_str
    )

    lines_map = {}
    for i, text in enumerate(data.get('text', [])):
        text = text.strip()
        if not text:
            continue
        conf = int(data['conf'][i]) if 'conf' in data and data['conf'][i] != '-1' else 50
        if conf < 10:  # Skip very low confidence noise
            continue
        block_num = data['block_num'][i] if 'block_num' in data else 0
        par_num = data['par_num'][i] if 'par_num' in data else 0
        line_num = data['line_num'][i] if 'line_num' in data else 0
        top = data['top'][i] if 'top' in data else 0
        left = data['left'][i] if 'left' in data else 0

        key = (block_num, par_num, line_num)
        if key not in lines_map:
            lines_map[key] = {"texts": [], "confs": [], "top": top, "left": left}
        lines_map[key]["texts"].append(text)
        lines_map[key]["confs"].append(conf)

    # Sort lines by vertical position (top) then horizontal position (left)
    sorted_keys = sorted(lines_map.keys(), key=lambda k: (lines_map[k]["top"], lines_map[k]["left"]))

    lines = []
    for k in sorted_keys:
        line_data = lines_map[k]
        line_text = " ".join(line_data["texts"]).strip()
        if line_text:
            avg_conf = sum(line_data["confs"]) / len(line_data["confs"])
            lines.append({
                "text": line_text,
                "confidence": round(avg_conf / 100.0, 3),
            })
    return lines


def extract_text_from_pdf(pdf_source) -> dict[str, Any]:
    """
    Extract text directly from PDF digital text layer using PyMuPDF.
    Returns structured lines and fields.
    """
    result: dict[str, Any] = {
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
        "confidence": 1.0,
        "error": None,
    }

    try:
        import fitz
        if isinstance(pdf_source, (bytes, bytearray)):
            doc = fitz.open(stream=pdf_source, filetype="pdf")
        elif isinstance(pdf_source, str) and os.path.exists(pdf_source):
            with open(pdf_source, "rb") as f:
                doc = fitz.open(stream=f.read(), filetype="pdf")
        else:
            doc = fitz.open(pdf_source)

        lines = []
        for page in doc:
            blocks = page.get_text("blocks")
            # Sort blocks by top, left
            blocks = sorted(blocks, key=lambda b: (b[1], b[0]))
            for b in blocks:
                block_text = b[4].strip()
                if block_text:
                    for l in block_text.splitlines():
                        clean_l = l.strip()
                        if clean_l:
                            lines.append({"text": clean_l, "confidence": 1.0})

        if lines:
            raw_text = " ".join(l["text"] for l in lines)
            result["success"] = True
            result["rawText"] = raw_text
            result["lines"] = lines
            result["confidence"] = 1.0
            result["fields"] = extract_fields(lines)
        else:
            result["error"] = "No digital text layer found in PDF"

    except Exception as e:
        logger.warning(f"PDF text layer extraction error: {e}")
        result["error"] = str(e)

    return result


def extract_text_from_image(image: np.ndarray) -> dict[str, Any]:
    """
    Run OCR on an image and return raw text plus structured fields.
    Uses PSM 3 (automatic page segmentation) with multi-mode fallback.
    """
    result: dict[str, Any] = {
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
            if len(image.shape) == 3:
                rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            else:
                rgb = image
            pil_image = Image.fromarray(rgb)
        else:
            pil_image = image

        # 1. Primary pass: PSM 3 (Fully automatic page segmentation)
        lines = _ocr_image_with_config(pytesseract, pil_image, '--psm 3')
        fields = extract_fields(lines) if lines else {}

        # 2. If essential name/certId missing, try PSM 4 (single column, variable sizes) or PSM 11
        if not lines or not fields.get("name"):
            for fallback_psm in ['--psm 4', '--psm 11', '--psm 6']:
                fb_lines = _ocr_image_with_config(pytesseract, pil_image, fallback_psm)
                if fb_lines:
                    fb_fields = extract_fields(fb_lines)
                    if fb_fields.get("name") and not fields.get("name"):
                        lines = fb_lines
                        fields = fb_fields
                        break
                    elif not lines:
                        lines = fb_lines
                        fields = fb_fields

        if not lines:
            # Fallback: simple string extraction
            raw_out = pytesseract.image_to_string(pil_image, config='--psm 3')
            raw_str = str(raw_out) if raw_out is not None else ""
            if raw_str.strip():
                for line in raw_str.strip().splitlines():
                    clean_l = line.strip()
                    if clean_l:
                        lines.append({"text": clean_l, "confidence": 0.5})
                fields = extract_fields(lines)

        if not lines:
            result["error"] = "No text found in image"
            return result

        raw_text = " ".join(l["text"] for l in lines if l["text"])
        avg_confidence = sum(l["confidence"] for l in lines) / len(lines)

        result["success"] = True
        result["rawText"] = raw_text
        result["lines"] = lines
        result["confidence"] = round(avg_confidence, 3)
        result["fields"] = fields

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
    r'\b(this\s+certificate\s+is\s+awarded\s+to|awarded\s+to|presented\s+to|conferred\s+upon|this\s+certifies\s+that|candidate\s+name|recipient\s+name|recipient|name)\b',
    re.IGNORECASE
)

ID_LABELS = re.compile(
    r'\b(cert(?:ificate)?\s*(?:id|no|number|code)|credential\s*(?:id|number)|verification\s*id|recognition\s*id)\b',
    re.IGNORECASE
)

COURSE_LABELS = re.compile(
    r'\b(for\s+successfully\s+completing|successfully\s+completed|completed\s+the\s+course|completion\s+of|course\s+titled|training\s+in|program\s+in|course)\b',
    re.IGNORECASE
)

DATE_LABELS = re.compile(
    r'\b(issue\s+date|completion\s+date|date\s+of\s+issue|awarded\s+date|date|issued?|completed?|awarded)\b',
    re.IGNORECASE
)

INSTITUTION_LABELS = re.compile(
    r'\b(offered\s+by|issued\s+by|authorized\s+by|provided\s+by|certified\s+by|awarded\s+by)\b',
    re.IGNORECASE
)

DATE_PATTERN = re.compile(
    r'\b(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}|\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}|\d{4}[/\-\.]\d{1,2}[/\-\.]\d{1,2})\b',
    re.IGNORECASE
)

UUID_PATTERN = re.compile(
    r'\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b'
)

CERT_ID_PATTERN = re.compile(
    r'\b[A-Za-z0-9]{6,}(?:[-_][A-Za-z0-9]+)*\b'
)

# ── Full-text targeted patterns (used before line-by-line pass) ───────────────
# Matches: "awarded to <Name> for" style — captures the actual recipient name
FULL_TEXT_NAME_PATTERN = re.compile(
    r'(?:this\s+certificate\s+is\s+awarded\s+to|awarded\s+to|presented\s+to|conferred\s+upon|this\s+certifies\s+that)\s+([A-Za-z][A-Za-z\s\.\-]{1,60?})\s+(?:for|in|on|has|successfully)',
    re.IGNORECASE
)

# Matches: "completing <Course> offered" or "completing <Course> through"
FULL_TEXT_COURSE_PATTERN = re.compile(
    r'(?:for\s+successfully\s+completing|successfully\s+completing|completed)\s+([A-Za-z0-9][A-Za-z0-9\s\-\:\'\&]{2,80?})\s+(?:offered|through|provided|authorized|at|by)',
    re.IGNORECASE
)

# Matches: "<date> Cisco" or "Director <date>" style endings on Cisco certs
FULL_TEXT_DATE_PATTERN = re.compile(
    r'(?:Completion\s+Date|Issued?|Date)[:\s]+(' + DATE_PATTERN.pattern + r')',
    re.IGNORECASE
)


def extract_fields(lines: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Rule-based field extraction from OCR lines.
    First attempts full-text regex on the entire concatenated raw text (handles
    multi-line sentences like Cisco Networking Academy certificates), then falls
    back to the label-proximity line-by-line pass for any still-missing fields.
    """
    fields: dict[str, Any] = {
        "name": None,
        "certificateId": None,
        "course": None,
        "issueDate": None,
        "institution": None,
    }

    texts = [l["text"].strip() for l in lines if l.get("text", "").strip()]
    # Full raw text — collapse line breaks into single spaces so multi-line
    # sentences become one searchable string
    full_raw = " ".join(texts)

    # ── Pass 1: Full-text patterns (sentence-level, handles split lines) ──────

    # Name: "awarded to <Name> for ..."
    if not fields["name"]:
        m = FULL_TEXT_NAME_PATTERN.search(full_raw)
        if m:
            name_candidate = m.group(1).strip()
            # Trim any trailing noise words that might have been captured
            name_candidate = re.split(r'\b(for|in|on|with|successfully)\b', name_candidate, flags=re.I)[0].strip()
            if name_candidate and len(name_candidate) >= 2:
                fields["name"] = name_candidate

    # Course: "completing <Course> offered by ..."
    if not fields["course"]:
        m = FULL_TEXT_COURSE_PATTERN.search(full_raw)
        if m:
            course_candidate = m.group(1).strip().strip(' .-:')
            if course_candidate and len(course_candidate) > 3:
                fields["course"] = course_candidate

    # Certificate ID: prefer UUID anywhere in the full text
    if not fields["certificateId"]:
        u_m = UUID_PATTERN.search(full_raw)
        if u_m:
            fields["certificateId"] = u_m.group(0)

    # Issue Date: look for labelled date in full text
    if not fields["issueDate"]:
        m = FULL_TEXT_DATE_PATTERN.search(full_raw)
        if m:
            fields["issueDate"] = m.group(1).strip()

    # Institution: keyword scan
    if not fields["institution"]:
        full_lower = full_raw.lower()
        if "cisco networking academy" in full_lower:
            fields["institution"] = "Cisco Networking Academy"
        elif "networking academy" in full_lower:
            fields["institution"] = "Networking Academy"
        elif "coursera" in full_lower:
            fields["institution"] = "Coursera"

    # ── Pass 2: Line-by-line label-proximity (for any remaining None fields) ──
    for i, text in enumerate(texts):
        # ── Name ──────────────────────────────────────────────
        if fields["name"] is None:
            m = NAME_LABELS.search(text)
            if m:
                after = text[m.end():].strip(' :-\t')
                after = re.split(r'\b(for|in|on|with|completion)\b', after, flags=re.I)[0].strip()
                if after and len(after) >= 2 and re.match(r'^[A-Za-z\s\.\-]+$', after):
                    fields["name"] = after
                elif i + 1 < len(texts):
                    cand = texts[i + 1].strip()
                    cand = re.split(r'\b(for|in|on|with|completion)\b', cand, flags=re.I)[0].strip()
                    if cand and len(cand) >= 2 and re.match(r'^[A-Za-z\s\.\-]+$', cand) and not re.match(r'^(for|in|of|to|successfully|completion)\b', cand, re.I):
                        fields["name"] = cand

        # ── Certificate ID ────────────────────────────────────
        if fields["certificateId"] is None:
            m = ID_LABELS.search(text)
            if m:
                after = text[m.end():].strip(' :-\t')
                id_m = UUID_PATTERN.search(after) or CERT_ID_PATTERN.search(after)
                if id_m:
                    fields["certificateId"] = id_m.group(0)
                elif i + 1 < len(texts):
                    id_m = UUID_PATTERN.search(texts[i + 1]) or CERT_ID_PATTERN.search(texts[i + 1])
                    if id_m:
                        fields["certificateId"] = id_m.group(0)

        # ── Course ────────────────────────────────────────────
        if fields["course"] is None:
            m = COURSE_LABELS.search(text)
            if m:
                after = text[m.end():].strip(' :-\t')
                after = re.split(r'\b(offered\s+by|through|at|program)\b', after, flags=re.I)[0].strip(' .:-')
                if after and len(after) > 3 and not re.match(r'^(the|a|an|course)\s*$', after, re.I):
                    fields["course"] = after
                elif i + 1 < len(texts):
                    cand = texts[i + 1].strip()
                    cand = re.split(r'\b(offered\s+by|through|at|program)\b', cand, flags=re.I)[0].strip(' .:-')
                    if cand and len(cand) > 3 and not re.match(r'^(offered|through|at|by|program)\b', cand, re.I):
                        fields["course"] = cand

        # ── Date ──────────────────────────────────────────────
        if fields["issueDate"] is None:
            m = DATE_LABELS.search(text)
            if m:
                d_m = DATE_PATTERN.search(text)
                if d_m:
                    fields["issueDate"] = d_m.group(0)
                elif i + 1 < len(texts):
                    d_m = DATE_PATTERN.search(texts[i + 1])
                    if d_m:
                        fields["issueDate"] = d_m.group(0)

        # ── Institution ───────────────────────────────────────
        if fields["institution"] is None:
            m = INSTITUTION_LABELS.search(text)
            if m:
                after = text[m.end():].strip(' :-\t')
                after = re.split(r'\b(through|at|program)\b', after, flags=re.I)[0].strip(' .:-')
                if after and len(after) > 3:
                    fields["institution"] = after
                elif i + 1 < len(texts):
                    cand = texts[i + 1].strip()
                    cand = re.split(r'\b(through|at|program)\b', cand, flags=re.I)[0].strip(' .:-')
                    if cand and len(cand) > 3:
                        fields["institution"] = cand

    # ── Pass 3: Blind fallbacks for anything still missing ────────────────────
    if not fields["certificateId"]:
        for text in texts:
            u_m = UUID_PATTERN.search(text)
            if u_m:
                fields["certificateId"] = u_m.group(0)
                break

    if not fields["issueDate"]:
        for text in texts:
            d_m = DATE_PATTERN.search(text)
            if d_m:
                fields["issueDate"] = d_m.group(0)
                break

    if not fields["institution"]:
        full_lower = full_raw.lower()
        if "cisco networking academy" in full_lower:
            fields["institution"] = "Cisco Networking Academy"
        elif "networking academy" in full_lower:
            fields["institution"] = "Networking Academy"
        elif "coursera" in full_lower:
            fields["institution"] = "Coursera"

    return fields
