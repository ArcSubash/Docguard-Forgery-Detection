"""
Rule-based Risk Scoring Engine.
Produces a 0-100 score and a final verdict based on evidence from all analysis checks.
All scoring weights are defined in SCORE_WEIGHTS and can be configured.
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# ── Scoring Weights ───────────────────────────────────────────────────────────
SCORE_WEIGHTS = {
    # Positive contributions
    "trusted_domain": +25,
    "official_page_retrieved": +20,
    "certificate_id_match": +20,
    "name_match": +15,
    "course_match": +10,
    "date_match": +5,
    "image_clean": +5,

    # Negative contributions
    "untrusted_domain": -40,
    "redirect_to_untrusted": -30,
    "certificate_id_mismatch": -35,
    "name_mismatch": -20,
    "course_mismatch": -15,
    "date_mismatch": -10,
    "image_suspicious_high": -15,
    "image_suspicious_medium": -8,
    "metadata_warning": -5,
    "no_https": -20,
}

# ── Verdict Thresholds ────────────────────────────────────────────────────────
VERDICT_THRESHOLDS = {
    "VERIFIED": 76,
    "NEEDS_REVIEW": 51,
    "SUSPICIOUS": 21,
}


def calculate_risk_score(analysis_data: dict) -> dict:
    """
    Calculate risk score and verdict from analysis results.
    
    Returns:
        {score, verdict, evidence}
    """
    score = 0
    evidence = []

    qr = analysis_data.get("qr", {})
    url = analysis_data.get("urlAnalysis", {})
    official = analysis_data.get("officialData", {})
    comparison = analysis_data.get("comparison", {})
    forensics = analysis_data.get("forensics", {})
    metadata = analysis_data.get("metadata", {})
    ocr = analysis_data.get("ocrResults", {})

    # ── Override Flags (rule overrides that force verdict regardless of score) ──
    force_possible_forgery = False
    force_unable_to_verify = False

    # ── QR / URL Analysis ─────────────────────────────────────────────────────
    qr_detected = qr.get("detected", False)
    url_analyzed = bool(url)
    trusted_domain = url.get("trustedDomain", False)
    final_redirect_trusted = url.get("safe", True)  # False if redirected to untrusted
    https_valid = url.get("https", False)
    official_retrieved = official.get("retrieved", False)

    if qr_detected:
        if trusted_domain:
            points = SCORE_WEIGHTS["trusted_domain"]
            score += points
            evidence.append({
                "check": "Trusted Verification Domain",
                "result": "PASS",
                "points": points,
                "description": f"QR URL leads to a trusted provider domain: {url.get('registeredDomain', 'unknown')}",
            })
        else:
            points = SCORE_WEIGHTS["untrusted_domain"]
            score += points
            evidence.append({
                "check": "Trusted Verification Domain",
                "result": "FAIL",
                "points": points,
                "description": f"QR URL domain is not in the trusted provider registry.",
            })

        if not https_valid:
            points = SCORE_WEIGHTS["no_https"]
            score += points
            evidence.append({
                "check": "HTTPS Verification",
                "result": "FAIL",
                "points": points,
                "description": "QR URL does not use HTTPS.",
            })

        # Redirect chain analysis
        redirect_chain = url.get("redirectChain", [])
        if redirect_chain and not url.get("safe", True):
            points = SCORE_WEIGHTS["redirect_to_untrusted"]
            score += points
            evidence.append({
                "check": "Redirect Chain",
                "result": "WARNING",
                "points": points,
                "description": "The QR code redirect chain leads to an untrusted destination.",
            })

    # ── Official Data Retrieval ───────────────────────────────────────────────
    if official_retrieved:
        points = SCORE_WEIGHTS["official_page_retrieved"]
        score += points
        evidence.append({
            "check": "Official Verification Page",
            "result": "PASS",
            "points": points,
            "description": "Official verification page was successfully retrieved.",
        })
    elif qr_detected and trusted_domain:
        # Trusted domain but page unavailable
        force_unable_to_verify = True
        evidence.append({
            "check": "Official Verification Page",
            "result": "FAIL",
            "points": 0,
            "description": "Trusted domain found but official verification page could not be accessed.",
        })

    # ── Field Comparison ──────────────────────────────────────────────────────
    if official_retrieved and comparison:

        # Name
        name_comp = comparison.get("name", {})
        if name_comp.get("uploaded") and name_comp.get("official"):
            if name_comp.get("match"):
                points = SCORE_WEIGHTS["name_match"]
                score += points
                evidence.append({
                    "check": "Name Verification",
                    "result": "MATCH",
                    "points": points,
                    "description": f"Name on document matches official record.",
                })
            else:
                points = SCORE_WEIGHTS["name_mismatch"]
                score += points
                force_possible_forgery = True
                evidence.append({
                    "check": "Name Verification",
                    "result": "MISMATCH",
                    "points": points,
                    "description": f"Name mismatch — Uploaded: '{name_comp.get('uploaded')}', Official: '{name_comp.get('official')}'",
                })

        # Certificate ID
        id_comp = comparison.get("certificateId", {})
        if id_comp.get("uploaded") and id_comp.get("official"):
            if id_comp.get("match"):
                points = SCORE_WEIGHTS["certificate_id_match"]
                score += points
                evidence.append({
                    "check": "Certificate ID Verification",
                    "result": "MATCH",
                    "points": points,
                    "description": "Certificate ID matches official record exactly.",
                })
            else:
                points = SCORE_WEIGHTS["certificate_id_mismatch"]
                score += points
                force_possible_forgery = True
                evidence.append({
                    "check": "Certificate ID Verification",
                    "result": "MISMATCH",
                    "points": points,
                    "description": f"Certificate ID mismatch — Uploaded: '{id_comp.get('uploaded')}', Official: '{id_comp.get('official')}'",
                })

        # Course
        course_comp = comparison.get("course", {})
        if course_comp.get("uploaded") and course_comp.get("official"):
            if course_comp.get("match"):
                points = SCORE_WEIGHTS["course_match"]
                score += points
                evidence.append({
                    "check": "Course Verification",
                    "result": "MATCH",
                    "points": points,
                    "description": "Course/program name matches official record.",
                })
            else:
                points = SCORE_WEIGHTS["course_mismatch"]
                score += points
                force_possible_forgery = True
                evidence.append({
                    "check": "Course Verification",
                    "result": "MISMATCH",
                    "points": points,
                    "description": f"Course mismatch — Uploaded: '{course_comp.get('uploaded')}', Official: '{course_comp.get('official')}'",
                })

        # Date
        date_comp = comparison.get("issueDate", {})
        if date_comp.get("uploaded") and date_comp.get("official"):
            if date_comp.get("match"):
                points = SCORE_WEIGHTS["date_match"]
                score += points
                evidence.append({
                    "check": "Date Verification",
                    "result": "MATCH",
                    "points": points,
                    "description": "Issue date matches official record.",
                })
            else:
                points = SCORE_WEIGHTS["date_mismatch"]
                score += points
                evidence.append({
                    "check": "Date Verification",
                    "result": "MISMATCH",
                    "points": points,
                    "description": f"Date mismatch — Uploaded: '{date_comp.get('uploaded')}', Official: '{date_comp.get('official')}'",
                })

    # ── Image Forensics ───────────────────────────────────────────────────────
    if forensics:
        suspicion = forensics.get("overallSuspicion", "LOW")
        if suspicion == "HIGH":
            points = SCORE_WEIGHTS["image_suspicious_high"]
            score += points
            evidence.append({
                "check": "Image Forensics",
                "result": "WARNING",
                "points": points,
                "description": f"High-severity image manipulation indicators detected.",
            })
        elif suspicion == "MEDIUM":
            points = SCORE_WEIGHTS["image_suspicious_medium"]
            score += points
            evidence.append({
                "check": "Image Forensics",
                "result": "WARNING",
                "points": points,
                "description": f"Medium-severity image anomalies detected.",
            })
        else:
            points = SCORE_WEIGHTS["image_clean"]
            score += points
            evidence.append({
                "check": "Image Forensics",
                "result": "PASS",
                "points": points,
                "description": "No significant image manipulation indicators detected.",
            })

    # ── Metadata ──────────────────────────────────────────────────────────────
    if metadata and metadata.get("warnings"):
        points = SCORE_WEIGHTS["metadata_warning"] * len(metadata["warnings"])
        score += points
        evidence.append({
            "check": "Metadata Analysis",
            "result": "WARNING",
            "points": points,
            "description": f"Metadata warnings: {'; '.join(metadata['warnings'][:3])}",
        })

    # ── Clamp Score ───────────────────────────────────────────────────────────
    final_score = max(0, min(100, score))

    # ── Determine Verdict ─────────────────────────────────────────────────────
    verdict = determine_verdict(
        score=final_score,
        qr_detected=qr_detected,
        trusted_domain=trusted_domain,
        official_retrieved=official_retrieved,
        force_possible_forgery=force_possible_forgery,
        force_unable_to_verify=force_unable_to_verify,
    )

    return {
        "riskScore": final_score,
        "verdict": verdict,
        "evidence": evidence,
    }


def determine_verdict(
    score: int,
    qr_detected: bool,
    trusted_domain: bool,
    official_retrieved: bool,
    force_possible_forgery: bool,
    force_unable_to_verify: bool,
) -> str:
    """
    Apply verdict rules with overrides.
    Numeric score is secondary to rule-based overrides.

    Verdict hierarchy:
    - POSSIBLE_FORGERY: field mismatch detected against official record
    - VERIFIED:         score >= 76, QR + official page confirmed
    - NEEDS_REVIEW:     score >= 51, official page retrieved but not all fields match
    - SUSPICIOUS:       score >= 21, forensics/metadata anomalies found (no QR path)
    - UNABLE_TO_VERIFY: score < 21 and no QR detected, nothing to go on
    """
    # Rule override: Forced POSSIBLE_FORGERY (only when we have an official record to compare against)
    if force_possible_forgery and official_retrieved and trusted_domain:
        return "POSSIBLE_FORGERY"

    # If official page was retrieved we can give a full verdict
    if official_retrieved:
        if force_unable_to_verify:
            return "UNABLE_TO_VERIFY"
        if score >= VERDICT_THRESHOLDS["VERIFIED"]:
            return "VERIFIED"
        elif score >= VERDICT_THRESHOLDS["NEEDS_REVIEW"]:
            return "NEEDS_REVIEW"
        else:
            return "SUSPICIOUS"

    # No official page retrieved (no QR, or trusted domain but page unreachable)
    # Fall back to forensics/metadata-only scoring
    if force_unable_to_verify:
        # Trusted domain found but page was unreachable — still use score for forensics hint
        if score >= VERDICT_THRESHOLDS["NEEDS_REVIEW"]:
            return "SUSPICIOUS"
        return "UNABLE_TO_VERIFY"

    # No QR at all — verdict is purely forensics + metadata based
    if not qr_detected:
        if score >= VERDICT_THRESHOLDS["NEEDS_REVIEW"]:
            return "NEEDS_REVIEW"
        elif score >= VERDICT_THRESHOLDS["SUSPICIOUS"]:
            return "SUSPICIOUS"
        else:
            return "UNABLE_TO_VERIFY"

    # QR detected but domain untrusted / page not fetched
    if score >= VERDICT_THRESHOLDS["NEEDS_REVIEW"]:
        return "SUSPICIOUS"
    elif score >= VERDICT_THRESHOLDS["SUSPICIOUS"]:
        return "SUSPICIOUS"
    else:
        return "UNABLE_TO_VERIFY"
