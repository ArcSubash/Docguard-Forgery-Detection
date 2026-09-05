"""
Main /analyze endpoint — orchestrates all analysis services.
"""
import os
import re
import json
import logging
import tempfile
from typing import Optional

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import JSONResponse

from app.services.qr_service import detect_qr_from_image
from app.services.url_security import follow_redirects_safely, check_trusted_domain
from app.services.ocr_service import extract_text_from_image, extract_text_from_pdf
from app.services.forensics_service import analyze_image_forensics
from app.services.metadata_service import extract_metadata
from app.services.comparison_service import run_comparison
from app.services.risk_engine import calculate_risk_score
from app.services.pdf_service import pdf_to_images, save_image_to_temp
from app.services.verification_service import fetch_and_extract


logger = logging.getLogger(__name__)

NETACAD_CERT_ID_RE = re.compile(
    r'cert(?:ificate)?\s*(?:id|#|no\.?)[:\s]+([a-zA-Z0-9]{8,}-[a-zA-Z0-9\-]+)',
    re.IGNORECASE,
)

# Match any netacad verify URL fragment embedded in text
NETACAD_URL_RE = re.compile(
    r'https?://(?:www\.)?netacad\.com/(?:recognitions/)?verify/([a-zA-Z0-9\-]+)',
    re.IGNORECASE,
)


def _extract_url_from_ocr_text(ocr_text: str) -> Optional[str]:
    """
    Extract a verification URL from OCR-extracted text (for image uploads).
    Tries the same strategies as the PDF text fallback:
      1. Netacad full verify URL
      2. Netacad Cert ID → build URL
      3. Any bare HTTPS URL that looks like a verification link
      4. Any bare HTTPS URL
    """
    if not ocr_text:
        return None

    # Strategy 1: Netacad full URL in OCR text
    m_url = NETACAD_URL_RE.search(ocr_text)
    if m_url:
        logger.info(f"[OCR Fallback] Found Netacad URL in OCR text: {m_url.group(0)}")
        return m_url.group(0).rstrip(".")

    # Strategy 2: Cisco Netacad Cert ID pattern → build URL
    m = NETACAD_CERT_ID_RE.search(ocr_text)
    if m:
        cert_id = m.group(1).strip()
        logger.info(f"[OCR Fallback] Found Netacad Cert ID in OCR text: {cert_id}")
        return f"https://www.netacad.com/recognitions/verify/{cert_id}"

    # Strategy 3: Any verify/credential/accomplishment URL
    m_verify = re.search(
        r'https?://[^\s\n\'"<>]{10,}(?:verify|credential|certificate|accomplishment)[^\s\n\'"<>]*',
        ocr_text, re.IGNORECASE
    )
    if m_verify:
        logger.info(f"[OCR Fallback] Found verify URL in OCR text: {m_verify.group(0)}")
        return m_verify.group(0).rstrip('.')

    # Strategy 4: Any bare HTTPS URL
    url_m = re.search(r'https://[^\s\n\'"<>]{10,}', ocr_text)
    if url_m:
        return url_m.group(0).rstrip('.')

    return None


def _extract_url_from_pdf_text(pdf_source) -> Optional[str]:
    """
    Fallback: extract a verification URL directly from the PDF.
    Extraction order (most reliable first):
      1. PDF link annotations (hyperlinks embedded as clickable elements)
      2. Cisco Netacad 'Cert ID: <id>' pattern in text layer
      3. Netacad verify URL directly in text layer
      4. Any bare https:// URL in text layer
    Returns a URL string or None.
    """
    try:
        import fitz
        if isinstance(pdf_source, (bytes, bytearray)):
            doc = fitz.open(stream=pdf_source, filetype="pdf")
        elif isinstance(pdf_source, str) and os.path.exists(pdf_source):
            with open(pdf_source, "rb") as f:
                doc = fitz.open(stream=f.read(), filetype="pdf")
        else:
            doc = fitz.open(pdf_source)

        # ── Strategy 1: PDF link annotations ─────────────────────────────────
        # Many providers (Netacad, Credly, etc.) embed the verify URL as a
        # clickable hyperlink annotation rather than printing it in the text layer.
        for page in doc:
            for link in page.get_links():
                uri = link.get("uri", "") or ""
                if not uri.startswith("http"):
                    continue
                # Prefer Netacad verify links
                if "netacad.com" in uri and "verify" in uri:
                    logger.info(f"[QR Fallback] Found Netacad link annotation: {uri}")
                    doc.close()
                    return uri.rstrip(".")
                # Also capture other trusted verify-looking URLs
                if re.search(r'verify|credential|certificate|accomplishment', uri, re.I):
                    logger.info(f"[QR Fallback] Found verify link annotation: {uri}")
                    doc.close()
                    return uri.rstrip(".")

        # ── Strategy 2 & 3: Text layer extraction ────────────────────────────
        full_text = ""
        for page in doc:
            full_text += page.get_text() + "\n"
        doc.close()

        # Cisco Netacad full URL in text
        m_url = NETACAD_URL_RE.search(full_text)
        if m_url:
            logger.info(f"[QR Fallback] Found Netacad URL in text: {m_url.group(0)}")
            return m_url.group(0).rstrip(".")

        # Cisco Netacad Cert ID pattern → build URL
        m = NETACAD_CERT_ID_RE.search(full_text)
        if m:
            cert_id = m.group(1).strip()
            logger.info(f"[QR Fallback] Found Netacad Cert ID in text: {cert_id}")
            return f"https://www.netacad.com/recognitions/verify/{cert_id}"

        # ── Strategy 4: Any bare HTTPS URL ────────────────────────────────────
        url_m = re.search(r'https://[^\s\n\'"<>]{10,}', full_text)
        if url_m:
            return url_m.group(0).rstrip('.')

    except Exception as e:
        logger.warning(f"PDF text URL extraction failed: {e}")
    return None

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
        file_type = file_type.strip().lower()
        suffix = f".{file_type}" if file_type in ["pdf", "png", "jpg", "jpeg"] else ".pdf"
        content = await file.read()
        print(f"[ANALYZE DEBUG] Read file bytes: {len(content)}, file_type: {file_type}")
        if not content:
            raise HTTPException(status_code=422, detail="Uploaded file is empty (0 bytes).")

        fd, temp_path = tempfile.mkstemp(suffix=suffix)
        os.write(fd, content)
        os.close(fd)
        temp_files.append(temp_path)
        print(f"[ANALYZE DEBUG] Temp file written to {temp_path}, size: {os.path.getsize(temp_path)}")

        # ── 2. Convert to image(s) ────────────────────────────────────────────
        if file_type == "pdf":
            try:
                images = pdf_to_images(content, dpi=300)
                print(f"[ANALYZE DEBUG] pdf_to_images returned {len(images)} images")
            except Exception as pdf_err:
                print(f"[ANALYZE DEBUG] pdf_to_images exception: {pdf_err}")
                raise HTTPException(status_code=422, detail=f"PDF conversion failed: {pdf_err}")
            if not images:
                print(f"[ANALYZE DEBUG] images is empty or falsey: {images}")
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

        # ── 3b. PDF text fallback (Cert ID / embedded URL) ────────────────────
        # When QR detection fails on a PDF, try extracting the verification URL
        # directly from the text layer (e.g. Cisco Netacad embeds 'Cert ID: <uuid>')
        if not qr_result["detected"] and file_type == "pdf":
            fallback_url = _extract_url_from_pdf_text(content)
            if fallback_url:
                logger.info(f"[QR Fallback] Found URL in PDF text: {fallback_url}")
                print(f"[ANALYZE DEBUG] QR fallback URL from PDF text: {fallback_url}")
                qr_result = {
                    "detected": True,
                    "url": fallback_url,
                    "rawData": fallback_url,
                    "points": None,
                    "method": "pdf_text_extraction",
                    "error": None,
                }
            else:
                qr_result["error"] = "No QR code or verification URL detected in the document."

        # ── 3c. OCR-based URL fallback for image files ────────────────────────
        # When QR detection fails on an image (PNG/JPG), run a quick OCR pass
        # to find any verification URL printed as text in the document.
        if not qr_result["detected"] and file_type != "pdf":
            try:
                quick_ocr = extract_text_from_image(primary_image)
                ocr_text = quick_ocr.get("rawText", "") or ""
                fallback_url = _extract_url_from_ocr_text(ocr_text)
                if fallback_url:
                    logger.info(f"[OCR Fallback] Found URL in image OCR text: {fallback_url}")
                    print(f"[ANALYZE DEBUG] QR fallback URL from OCR text: {fallback_url}")
                    qr_result = {
                        "detected": True,
                        "url": fallback_url,
                        "rawData": fallback_url,
                        "points": None,
                        "method": "ocr_text_extraction",
                        "error": None,
                    }
                else:
                    qr_result["error"] = "No QR code or verification URL detected in the document."
            except Exception as ocr_fallback_err:
                logger.warning(f"OCR URL fallback failed: {ocr_fallback_err}")
                qr_result["error"] = "No QR code or verification URL detected in the document."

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
                "safe": None,
                "https": None,
                "trustedDomain": None,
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

        # ── 6. OCR & Text Extraction ──────────────────────────────────────────
        ocr_result = extract_text_from_image(primary_image)
        if file_type == "pdf" and content:
            try:
                pdf_text_result = extract_text_from_pdf(content)
                if pdf_text_result.get("success"):
                    img_fields = ocr_result.get("fields", {}) or {}
                    pdf_fields = pdf_text_result.get("fields", {}) or {}
                    for f_key in ["name", "certificateId", "course", "issueDate", "institution"]:
                        if not img_fields.get(f_key) and pdf_fields.get(f_key):
                            img_fields[f_key] = pdf_fields[f_key]
                    ocr_result["fields"] = img_fields
                    if not ocr_result.get("rawText"):
                        ocr_result["rawText"] = pdf_text_result.get("rawText")
                    ocr_result["success"] = True
            except Exception as pdf_ocr_err:
                logger.warning(f"Supplementing OCR with PDF text failed: {pdf_ocr_err}")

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
