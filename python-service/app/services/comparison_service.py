"""
Comparison Engine — normalizes and compares OCR-extracted data vs official data.
Uses controlled fuzzy matching for names, exact matching for IDs.
"""
import re
import unicodedata
import logging
from difflib import SequenceMatcher
from typing import Optional
from datetime import datetime

logger = logging.getLogger(__name__)


def normalize_text(text: str) -> str:
    """Normalize text for comparison: lowercase, strip, collapse whitespace, Unicode normalize."""
    if not text:
        return ""
    # Unicode normalize (NFC)
    text = unicodedata.normalize("NFC", text)
    # Lowercase
    text = text.lower()
    # Remove punctuation at boundaries
    text = re.sub(r'[^\w\s]', ' ', text)
    # Collapse whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def fuzzy_similarity(a: str, b: str) -> float:
    """Compute similarity ratio between two normalized strings using SequenceMatcher."""
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def compare_name(uploaded: Optional[str], official: Optional[str]) -> dict:
    """
    Compare names with fuzzy matching.
    Threshold: 0.85 similarity = MATCH
    """
    result = {
        "match": False,
        "uploaded": uploaded,
        "official": official,
        "similarity": None,
    }
    if not uploaded or not official:
        return result

    norm_uploaded = normalize_text(uploaded)
    norm_official = normalize_text(official)

    similarity = fuzzy_similarity(norm_uploaded, norm_official)
    result["similarity"] = round(similarity, 3)
    result["match"] = similarity >= 0.85

    return result


def compare_certificate_id(uploaded: Optional[str], official: Optional[str]) -> dict:
    """Certificate ID uses EXACT matching only (after stripping whitespace)."""
    result = {
        "match": False,
        "uploaded": uploaded,
        "official": official,
    }
    if not uploaded or not official:
        return result

    # Only strip whitespace and normalize case
    up = uploaded.strip().upper()
    off = official.strip().upper()
    result["match"] = up == off
    return result


def normalize_date(date_str: str) -> Optional[str]:
    """Try to parse a date string into ISO format YYYY-MM-DD."""
    if not date_str:
        return None

    date_str = date_str.strip()
    formats = [
        "%d/%m/%Y", "%m/%d/%Y", "%Y-%m-%d", "%d-%m-%Y",
        "%B %d, %Y", "%d %B %Y", "%b %d, %Y", "%d %b %Y",
        "%Y/%m/%d", "%d.%m.%Y",
    ]
    for fmt in formats:
        try:
            dt = datetime.strptime(date_str, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def compare_date(uploaded: Optional[str], official: Optional[str]) -> dict:
    """Compare dates after normalizing to ISO format."""
    result = {
        "match": False,
        "uploaded": uploaded,
        "official": official,
    }
    if not uploaded or not official:
        return result

    up_iso = normalize_date(uploaded)
    off_iso = normalize_date(official)

    if up_iso and off_iso:
        result["match"] = up_iso == off_iso
    else:
        # Fall back to normalized string comparison
        result["match"] = normalize_text(uploaded) == normalize_text(official)

    return result


def compare_course(uploaded: Optional[str], official: Optional[str]) -> dict:
    """Compare course names with fuzzy matching (threshold 0.80)."""
    result = {
        "match": False,
        "uploaded": uploaded,
        "official": official,
        "similarity": None,
    }
    if not uploaded or not official:
        return result

    norm_up = normalize_text(uploaded)
    norm_off = normalize_text(official)

    similarity = fuzzy_similarity(norm_up, norm_off)
    result["similarity"] = round(similarity, 3)
    result["match"] = similarity >= 0.80

    return result


def run_comparison(uploaded_fields: dict, official_fields: dict) -> dict:
    """
    Compare all fields and return structured comparison results.
    """
    comparison = {
        "name": compare_name(uploaded_fields.get("name"), official_fields.get("name")),
        "certificateId": compare_certificate_id(
            uploaded_fields.get("certificateId"), official_fields.get("certificateId")
        ),
        "course": compare_course(uploaded_fields.get("course"), official_fields.get("course")),
        "issueDate": compare_date(
            uploaded_fields.get("issueDate"), official_fields.get("issueDate")
        ),
    }

    # Overall match: all available fields must match
    available_comparisons = [
        v for v in comparison.values()
        if v.get("uploaded") is not None and v.get("official") is not None
    ]

    comparison["overallMatch"] = (
        all(c["match"] for c in available_comparisons)
        if available_comparisons
        else None
    )

    return comparison
