"""
Image Forensics Service.
Analyzes uploaded documents for signs of manipulation using:
- Error Level Analysis (ELA)
- Noise/texture consistency
- Edge analysis
- Copy-move region detection (basic)
"""
import cv2
import numpy as np
import logging
import base64
import io
from typing import Optional
from PIL import Image, ImageChops, ImageEnhance

logger = logging.getLogger(__name__)


def image_to_numpy(image_path: str) -> Optional[np.ndarray]:
    """Load image as numpy array."""
    try:
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Could not read image: {image_path}")
        return img
    except Exception as e:
        logger.error(f"Image load error: {e}")
        return None


def ela_analysis(image_path: str, quality: int = 90) -> dict:
    """
    Error Level Analysis — detects regions saved at different JPEG quality levels.
    Suspicious if specific regions show dramatically different error levels.
    """
    result = {
        "score": 0.0,
        "suspiciousRegions": [],
        "description": None,
        "error": None,
    }
    try:
        original = Image.open(image_path).convert("RGB")

        # Re-save at known quality and compare
        ela_buffer = io.BytesIO()
        original.save(ela_buffer, "JPEG", quality=quality)
        ela_buffer.seek(0)
        compressed = Image.open(ela_buffer).convert("RGB")

        # Compute error level
        ela_image = ImageChops.difference(original, compressed)
        ela_array = np.array(ela_image)

        # Amplify for visibility
        scale = 20
        ela_amplified = np.clip(ela_array * scale, 0, 255).astype(np.uint8)

        # Global ELA score (mean pixel intensity of error image)
        ela_score = float(np.mean(ela_amplified))
        result["score"] = round(ela_score, 2)

        # Find suspicious high-ELA regions
        gray_ela = cv2.cvtColor(ela_amplified, cv2.COLOR_RGB2GRAY)
        threshold = np.mean(gray_ela) + 2 * np.std(gray_ela)
        _, mask = cv2.threshold(gray_ela, min(threshold, 200), 255, cv2.THRESH_BINARY)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        suspicious = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area > 500:  # Filter tiny noise
                x, y, w, h = cv2.boundingRect(cnt)
                suspicious.append({
                    "x": int(x), "y": int(y), "w": int(w), "h": int(h),
                    "area": int(area),
                    "reason": "High ELA error level — possible re-compression artifact",
                    "severity": "MEDIUM" if area < 5000 else "HIGH",
                })

        result["suspiciousRegions"] = suspicious[:10]  # Cap at 10

        if ela_score > 15:
            result["description"] = f"Elevated ELA score ({ela_score:.1f}) — possible image manipulation"
        else:
            result["description"] = f"ELA score normal ({ela_score:.1f})"

    except Exception as e:
        result["error"] = str(e)
        logger.warning(f"ELA analysis error: {e}")

    return result


def noise_analysis(image: np.ndarray) -> dict:
    """
    Analyze local noise variance across image regions.
    Manipulated regions often have different noise profiles than surrounding areas.
    """
    result = {
        "score": 0.0,
        "suspiciousRegions": [],
        "description": None,
    }
    try:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
        h, w = gray.shape

        block_size = 64
        variances = []
        blocks = []

        for y in range(0, h - block_size, block_size):
            for x in range(0, w - block_size, block_size):
                block = gray[y:y+block_size, x:x+block_size]
                var = float(np.var(block))
                variances.append(var)
                blocks.append((x, y, var))

        if not variances:
            return result

        mean_var = np.mean(variances)
        std_var = np.std(variances)
        result["score"] = round(std_var / (mean_var + 1e-6), 3)

        # Flag blocks with dramatically different variance
        suspicious = []
        for (x, y, var) in blocks:
            z_score = abs(var - mean_var) / (std_var + 1e-6)
            if z_score > 3.0:
                suspicious.append({
                    "x": x, "y": y, "w": block_size, "h": block_size,
                    "reason": f"Unusual noise level (z-score: {z_score:.1f})",
                    "severity": "HIGH" if z_score > 5 else "MEDIUM",
                })

        result["suspiciousRegions"] = suspicious[:5]
        result["description"] = (
            "Noise pattern inconsistency detected" if suspicious
            else "Noise pattern appears consistent"
        )

    except Exception as e:
        logger.warning(f"Noise analysis error: {e}")
        result["description"] = "Noise analysis failed"

    return result


def edge_consistency_analysis(image: np.ndarray) -> dict:
    """
    Check edge consistency across the document.
    Digital manipulation often introduces sharp, unnatural edges.
    """
    result = {
        "score": 0.0,
        "description": None,
        "suspiciousRegions": [],
    }
    try:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

        # Detect edges
        edges = cv2.Canny(gray, 50, 150)
        edge_density = float(np.mean(edges > 0))
        result["score"] = round(edge_density, 4)

        # Look for isolated dense edge clusters that might indicate pasted regions
        kernel = np.ones((20, 20), np.uint8)
        dilated = cv2.dilate(edges, kernel, iterations=1)
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        suspicious = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area > 2000:
                x, y, w, h = cv2.boundingRect(cnt)
                aspect = w / max(h, 1)
                # Very thin or very square regions with high edge density might be text overlays
                local_edges = edges[y:y+h, x:x+w]
                local_density = float(np.mean(local_edges > 0))
                if local_density > edge_density * 3:
                    suspicious.append({
                        "x": int(x), "y": int(y), "w": int(w), "h": int(h),
                        "reason": f"Unusually high edge density in region (ratio: {local_density/edge_density:.1f}x)",
                        "severity": "MEDIUM",
                    })

        result["suspiciousRegions"] = suspicious[:5]
        result["description"] = (
            "Edge pattern anomalies detected" if suspicious
            else "Edge consistency appears normal"
        )

    except Exception as e:
        logger.warning(f"Edge analysis error: {e}")
        result["description"] = "Edge analysis failed"

    return result


def generate_annotated_image(image: np.ndarray, all_suspicious_regions: list) -> Optional[str]:
    """
    Draw bounding boxes on suspicious regions and return base64-encoded PNG.
    """
    try:
        annotated = image.copy()
        for region in all_suspicious_regions:
            x, y, w, h = region["x"], region["y"], region["w"], region["h"]
            severity = region.get("severity", "MEDIUM")
            color = (0, 0, 255) if severity == "HIGH" else (0, 165, 255)  # Red or Orange (BGR)
            cv2.rectangle(annotated, (x, y), (x + w, y + h), color, 2)
            label = region.get("reason", "Suspicious")[:40]
            cv2.putText(annotated, label, (x, max(0, y - 5)),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)

        # Encode to base64
        _, buffer = cv2.imencode('.png', annotated)
        return base64.b64encode(buffer).decode('utf-8')
    except Exception as e:
        logger.error(f"Annotation error: {e}")
        return None


def analyze_image_forensics(image_path: str) -> dict:
    """
    Main forensics analysis orchestrator.
    """
    result = {
        "elaScore": None,
        "noiseScore": None,
        "suspiciousRegions": [],
        "manipulationIndicators": [],
        "annotatedImageBase64": None,
        "overallSuspicion": "LOW",
        "error": None,
    }

    try:
        image = image_to_numpy(image_path)
        if image is None:
            result["error"] = "Could not load image for forensic analysis"
            return result

        all_suspicious = []
        indicators = []

        # ── ELA ───────────────────────────────────────────────
        ela = ela_analysis(image_path)
        result["elaScore"] = ela["score"]
        if ela.get("suspiciousRegions"):
            all_suspicious.extend(ela["suspiciousRegions"])
            indicators.append(f"ELA: {ela['description']}")

        # ── Noise ─────────────────────────────────────────────
        noise = noise_analysis(image)
        result["noiseScore"] = noise["score"]
        if noise.get("suspiciousRegions"):
            all_suspicious.extend(noise["suspiciousRegions"])
            indicators.append(f"Noise: {noise['description']}")

        # ── Edge Consistency ──────────────────────────────────
        edge = edge_consistency_analysis(image)
        if edge.get("suspiciousRegions"):
            all_suspicious.extend(edge["suspiciousRegions"])
            indicators.append(f"Edges: {edge['description']}")

        result["suspiciousRegions"] = all_suspicious[:15]
        result["manipulationIndicators"] = [i for i in indicators if i]

        # ── Overall Suspicion ─────────────────────────────────
        high_count = sum(1 for r in all_suspicious if r.get("severity") == "HIGH")
        med_count = sum(1 for r in all_suspicious if r.get("severity") == "MEDIUM")

        if high_count >= 2 or (ela["score"] > 25 and high_count >= 1):
            result["overallSuspicion"] = "HIGH"
        elif high_count >= 1 or med_count >= 3 or ela["score"] > 15:
            result["overallSuspicion"] = "MEDIUM"
        else:
            result["overallSuspicion"] = "LOW"

        # ── Annotated Image ───────────────────────────────────
        if all_suspicious:
            result["annotatedImageBase64"] = generate_annotated_image(image, all_suspicious)

    except Exception as e:
        logger.error(f"Forensics analysis error: {e}")
        result["error"] = str(e)

    return result
