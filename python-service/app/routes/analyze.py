"""
Main /analyze endpoint — orchestrates all analysis services.
"""
import os
import json
import logging
import tempfile
from typing import Optional

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse

from app.services.qr_service import detect_qr_from_image
from app.services.url_security import follow_redirects_safely, check_trusted_domain
from app.services.ocr_service import extract_text_from_image
from app.services.forensics_service import analyze_image_forensics
from app.services.metadata_service import extract_metadata
from app.services.comparison_service import run_comparison
from app.services.risk_engine import calculate_risk_score
from app.services.pdf_service import pdf_to_images, save_image_to_temp
from app.services.verification_service import fetch_and_extract

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/analyze")
async def analyze_document(
    file: UploadFile = File(...),
    document_id: str = Form(...),
    file_type: str = Form(...),
    providers: str = Form(default="[]"),
):
    """
    Main analysis endpoint. Orchestrates:
    1. File preprocessing (PDF → image)
    2. QR detection
    3. URL security + trusted domain check
    4. Official verification page retrieval
    5. OCR
    6. Data comparison
    7. Image forensics
    8. Metadata analysis
    9. Risk scoring + verdict
    """
    temp_files = []
    result = {
        "documentId": document_id,
        "qr": {},
        "urlAnalysis": {},
        "officialData": {"retrieved": False},
        "ocrResults": {"success": False},
        "comparison": {},
        "forensics": {},
        "metadata": {},
        "riskScore": 0,
        "verdict": "UNABLE_TO_VERIFY",
        "evidence": [],
        "stages": {
            "fileValidated": True,
            "qrDetected": False,
            "urlAnalyzed": False,
            "officialPageRetrieved": False,
            "ocrCompleted": False,
            "dataCompared": False,
            "forensicsCompleted": False,
            "riskCalculated": False,
        },
    }

    try:
        # Parse providers config
        try:
            providers_list = json.loads(providers)
        except Exception:
            providers_list = []

        # ── 1. Save uploaded file to temp ─────────────────────────────────────
        suffix = f".{file_type}" if file_type in ["pdf", "png", "jpg", "jpeg"] else ".pdf"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await file.read()
            tmp.write(content)
            temp_path = tmp.name
        temp_files.append(temp_path)

        # ── 2. Convert to image(s) ────────────────────────────────────────────
        if file_type == "pdf":
            images = pdf_to_images(temp_path)
            if not images:
                raise HTTPException(status_code=422, detail="Could not render PDF to image.")
            primary_image = images[0]
        else:
            import cv2
            primary_image = cv2.imread(temp_path)
            if primary_image is None:
                raise HTTPException(status_code=422, detail="Could not read image file.")
            images = [primary_image]

        # Save primary image for forensics (needs file path)
        primary_image_path = save_image_to_temp(primary_image)
        temp_files.append(primary_image_path)

        # ── 3. QR Detection ───────────────────────────────────────────────────
        qr_result = {"detected": False, "url": None, "rawData": None, "error": None}
        for img in images:
            qr = detect_qr_from_image(img)
            if qr["detected"]:
                qr_result = qr
                break

        if not qr_result["detected"] and not qr_result.get("error"):
            qr_result["error"] = "No QR code detected in the document."

        result["qr"] = qr_result
        result["stages"]["qrDetected"] = qr_result["detected"]

        # ── 4. URL Security Analysis ──────────────────────────────────────────
        url_analysis = {}
        if qr_result["detected"] and qr_result.get("url"):
            qr_url = qr_result["url"]

            # Get all trusted domains from all active providers
            all_trusted_domains = []
            for p in providers_list:
                all_trusted_domains.extend(p.get("trustedDomains", []))

            # Check initial domain
            domain_check = check_trusted_domain(qr_url, providers_list)

            # Follow redirects safely
            redirect_result = follow_redirects_safely(qr_url, all_trusted_domains)

            url_analysis = {
                **redirect_result,
                "providerId": domain_check["providerId"],
                "providerName": domain_check["providerName"],
            }
            result["stages"]["urlAnalyzed"] = True
        else:
            url_analysis = {
                "safe": False,
                "https": False,
                "trustedDomain": False,
                "error": "No QR URL to analyze",
            }

        result["urlAnalysis"] = url_analysis

        # ── 5. Official Verification Page Retrieval ───────────────────────────
        official_data = {"retrieved": False, "error": None}
        if url_analysis.get("safe") and url_analysis.get("trustedDomain") and url_analysis.get("finalUrl"):
            final_url = url_analysis["finalUrl"]
            official_data = fetch_and_extract(final_url, providers_list)
            result["stages"]["officialPageRetrieved"] = official_data.get("retrieved", False)

        result["officialData"] = official_data

        # ── 6. OCR ────────────────────────────────────────────────────────────
        ocr_result = extract_text_from_image(primary_image)
        result["ocrResults"] = ocr_result
        result["stages"]["ocrCompleted"] = ocr_result.get("success", False)

        # ── 7. Data Comparison ────────────────────────────────────────────────
        comparison = {}
        if ocr_result.get("success") and official_data.get("retrieved"):
            uploaded_fields = ocr_result.get("fields", {})
            official_fields = {
                "name": official_data.get("name"),
                "certificateId": official_data.get("certificateId"),
                "course": official_data.get("course"),
                "issueDate": official_data.get("issueDate"),
            }
            comparison = run_comparison(uploaded_fields, official_fields)
            result["stages"]["dataCompared"] = True

        result["comparison"] = comparison

        # ── 8. Image Forensics ────────────────────────────────────────────────
        forensics = analyze_image_forensics(primary_image_path)
        result["forensics"] = forensics
        result["stages"]["forensicsCompleted"] = True

        # ── 9. Metadata Analysis ──────────────────────────────────────────────
        metadata = extract_metadata(temp_path, file_type)
        result["metadata"] = metadata

        # ── 10. Risk Scoring ──────────────────────────────────────────────────
        scoring = calculate_risk_score({
            "qr": qr_result,
            "urlAnalysis": url_analysis,
            "officialData": official_data,
            "comparison": comparison,
            "forensics": forensics,
            "metadata": metadata,
            "ocrResults": ocr_result,
        })

        result["riskScore"] = scoring["riskScore"]
        result["verdict"] = scoring["verdict"]
        result["evidence"] = scoring["evidence"]
        result["stages"]["riskCalculated"] = True

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Analysis error for document {document_id}: {e}", exc_info=True)
        result["verdict"] = "UNABLE_TO_VERIFY"
        result["evidence"].append({
            "check": "Analysis Process",
            "result": "ERROR",
            "points": 0,
            "description": f"Analysis encountered an error: {str(e)}",
        })

    finally:
        # ── Cleanup temp files ────────────────────────────────────────────────
        for temp_file in temp_files:
            try:
                if os.path.exists(temp_file):
                    os.unlink(temp_file)
            except Exception:
                pass

    return JSONResponse(content=result)
