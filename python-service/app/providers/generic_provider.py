"""
Generic fallback provider — tries common patterns across any verification page.
Uses OpenGraph, JSON-LD, and text pattern matching.
"""
import re
import logging
from typing import Any
from bs4 import BeautifulSoup
from .base_provider import VerificationProvider

logger = logging.getLogger(__name__)


class GenericProvider(VerificationProvider):
    name = "generic"
    trusted_domains = []

    def is_supported(self, url: str) -> bool:
        return True  # Fallback — always supported

    def extract_verification_data(self, page_content: str, url: str) -> dict[str, Any]:
        """Generic extraction using common patterns."""
        data: dict[str, Any] = {}
        try:
            soup = BeautifulSoup(page_content, "lxml")
            page_text = soup.get_text(separator=" ", strip=True)

            # JSON-LD
            for script in soup.find_all("script", {"type": "application/ld+json"}):
                try:
                    import json
                    ld = json.loads(script.string)
                    if isinstance(ld, dict):
                        data["name"] = ld.get("name") or ld.get("participant") or ld.get("recipient")
                        data["course"] = ld.get("educationalCredentialAwarded") or ld.get("about")
                        data["issueDate"] = ld.get("dateCreated") or ld.get("datePublished")
                        data["institution"] = ld.get("provider") or ld.get("author", {}).get("name") if isinstance(ld.get("author"), dict) else ld.get("author")
                        if any(data.values()):
                            break
                except Exception:
                    continue

            # OpenGraph fallback
            if not data.get("course"):
                og_title = soup.find("meta", {"property": "og:title"})
                if og_title:
                    data["course"] = og_title.get("content", "").strip()

            # Meta description
            if not data.get("name"):
                desc = soup.find("meta", {"name": "description"})
                if desc:
                    content = desc.get("content", "")
                    name_match = re.search(
                        r'([A-Z][a-z]+ [A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?:has |earned |completed )',
                        content
                    )
                    if name_match:
                        data["name"] = name_match.group(1)

            # Text pattern matching
            name_patterns = [
                r'awarded to[:\s]+([A-Za-z\s\.]+)',
                r'certifies that[:\s]+([A-Za-z\s\.]+)',
                r'presented to[:\s]+([A-Za-z\s\.]+)',
                r'([A-Z][a-z]+ (?:[A-Z][a-z]+ )?[A-Z][a-z]+)\s+has completed',
            ]
            if not data.get("name"):
                for pattern in name_patterns:
                    match = re.search(pattern, page_text, re.IGNORECASE)
                    if match:
                        candidate = match.group(1).strip()
                        if 2 < len(candidate) < 60:
                            data["name"] = candidate
                            break

            # Certificate ID from URL or page
            id_patterns = [
                r'/verify/([A-Z0-9\-]{6,})',
                r'/certificate/([A-Z0-9\-]{6,})',
                r'(?:certificate|credential|verification)\s+(?:id|number|no)[:\s]+([A-Z0-9\-]{6,})',
            ]
            if not data.get("certificateId"):
                for pattern in id_patterns:
                    match = re.search(pattern, url + " " + page_text, re.IGNORECASE)
                    if match:
                        data["certificateId"] = match.group(1).strip()
                        break

            # Date
            date_match = re.search(
                r'(?:completed|issued|awarded|date)[:\s]+(\w+\s+\d{1,2},?\s+\d{4}|\d{1,2}[/\-]\d{1,2}[/\-]\d{4})',
                page_text, re.IGNORECASE
            )
            if date_match and not data.get("issueDate"):
                data["issueDate"] = date_match.group(1).strip()

        except Exception as e:
            logger.error(f"Generic extraction error: {e}")
            data["extractionError"] = str(e)

        return data
