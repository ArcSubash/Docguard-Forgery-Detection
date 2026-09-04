"""
QR Code detection and decoding service.
Uses OpenCV's built-in QR detector with pyzbar as fallback.
"""
import cv2
import numpy as np
import logging
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


def preprocess_for_qr(image: np.ndarray) -> list[np.ndarray]:
    """
    Generate multiple preprocessed versions of an image to improve QR detection success rate.
    """
    variants = [image]  # original

    # Grayscale
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image.copy()
    variants.append(gray)

    # Threshold (OTSU)
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    variants.append(thresh)

    # Sharpened
    kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])
    sharpened = cv2.filter2D(gray, -1, kernel)
    variants.append(sharpened)

    # Scaled up (for small QR codes)
    h, w = gray.shape[:2]
    if max(h, w) < 1000:
        scaled = cv2.resize(gray, (w * 2, h * 2), interpolation=cv2.INTER_CUBIC)
        variants.append(scaled)

    return variants


def detect_qr_opencv(image: np.ndarray) -> Tuple[Optional[str], Optional[list]]:
    """Try OpenCV QR detector."""
    detector = cv2.QRCodeDetector()
    try:
        data, points, _ = detector.detectAndDecode(image)
        if data:
            pts = points[0].tolist() if points is not None else None
            return data, pts
    except Exception:
        pass
    return None, None


def detect_qr_pyzbar(image: np.ndarray) -> Tuple[Optional[str], Optional[list]]:
    """Try pyzbar decoder as fallback."""
    try:
        from pyzbar.pyzbar import decode
        decoded = decode(image)
        for obj in decoded:
            if obj.type == 'QRCODE':
                data = obj.data.decode('utf-8', errors='replace')
                rect = obj.rect
                pts = [
                    [rect.left, rect.top],
                    [rect.left + rect.width, rect.top],
                    [rect.left + rect.width, rect.top + rect.height],
                    [rect.left, rect.top + rect.height],
                ]
                return data, pts
    except ImportError:
        logger.warning("pyzbar not available, skipping fallback")
    except Exception as e:
        logger.warning(f"pyzbar error: {e}")
    return None, None


def detect_qr_from_image(image: np.ndarray) -> dict:
    """
    Main QR detection entry point.
    Returns: {detected, url, rawData, points, method, error}
    """
    result = {
        "detected": False,
        "url": None,
        "rawData": None,
        "points": None,
        "method": None,
        "error": None,
    }

    try:
        variants = preprocess_for_qr(image)

        for i, variant in enumerate(variants):
            # Try OpenCV
            data, pts = detect_qr_opencv(variant)
            if data:
                result.update({"detected": True, "rawData": data, "points": pts, "method": "opencv"})
                break

            # Try pyzbar
            data, pts = detect_qr_pyzbar(variant)
            if data:
                result.update({"detected": True, "rawData": data, "points": pts, "method": "pyzbar"})
                break

        if result["detected"] and result["rawData"]:
            raw = result["rawData"].strip()
            # Extract URL — handle both raw URLs and JSON/text with embedded URL
            if raw.startswith(("http://", "https://")):
                result["url"] = raw
            else:
                # Try to find URL in the data
                import re
                url_match = re.search(r'https?://[^\s"\'<>]+', raw)
                if url_match:
                    result["url"] = url_match.group(0)
                else:
                    result["url"] = None
                    result["error"] = "QR code detected but contains no recognizable URL"

    except Exception as e:
        logger.error(f"QR detection error: {e}")
        result["error"] = f"QR detection failed: {str(e)}"

    return result
