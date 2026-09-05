"""
Coursera certificate verification provider.
Parses Coursera accomplishment/verify pages.
"""
import re
import logging
from typing import Any
from bs4 import BeautifulSoup
from .base_provider import VerificationProvider

logger = logging.getLogger(__name__)

COURSERA_DOMAINS = ["coursera.org"]
COURSERA_URL_PATTERN = re.compile(r'coursera\.org/account/accomplishments/verify/|coursera\.org/verify/')


class CourseraProvider(VerificationProvider):
    name = "coursera"
    trusted_domains = COURSERA_DOMAINS

    def is_supported(self, url: str) -> bool:
        return bool(COURSERA_URL_PATTERN.search(url))

    def extract_verification_data(self, page_content: str, url: str) -> dict[str, Any]:
        """
        Parse Coursera certificate verification page.
        Coursera renders some content server-side that can be extracted from HTML.
        """
        data: dict[str, Any] = {}
        try:
            soup = BeautifulSoup(page_content, "lxml")

            # Try multiple selector strategies (Coursera's HTML structure may vary)
            # Strategy 1: Look for structured data in JSON-LD
            json_ld = soup.find("script", {"type": "application/ld+json"})
            if json_ld:
                import json
                try:
                    ld_data = json.loads(json_ld.string)
                    if isinstance(ld_data, dict):
                        data["name"] = ld_data.get("name") or ld_data.get("participant")
                        data["course"] = ld_data.get("educationalCredentialAwarded") or ld_data.get("name")
                        data["issueDate"] = ld_data.get("dateCreated") or ld_data.get("startDate")
                        data["institution"] = ld_data.get("educationalOrganization") or "Coursera"
                except Exception:
                    pass

            # Strategy 2: HTML meta tags / OpenGraph
            og_title = soup.find("meta", {"property": "og:title"})
            if og_title and not data.get("course"):
                data["course"] = og_title.get("content", "").strip()

            # Strategy 3: Common Coursera page elements
            # Certificate ID from URL
            cert_id_match = re.search(r'/verify/([A-Z0-9]+)', url)
            if cert_id_match:
                data["certificateId"] = cert_id_match.group(1)

            # Look for recipient name in page text
            page_text = soup.get_text(separator=" ", strip=True)

            # Name patterns
            name_patterns = [
                r'awarded to\s+([A-Z][a-z]+ [A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
                r'certifies that\s+([A-Z][a-z]+ [A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
                r'([A-Z][a-z]+ [A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+has (?:successfully )?completed',
            ]
            if not data.get("name"):
                for pattern in name_patterns:
                    match = re.search(pattern, page_text, re.IGNORECASE)
                    if match:
                        data["name"] = match.group(1).strip()
                        break

            # Date patterns
            date_match = re.search(
                r'(?:completed|issued|awarded)[:\s]+(\w+ \d{1,2},?\s+\d{4}|\d{1,2}[\s/]\w+[\s/]\d{4})',
                page_text, re.IGNORECASE
            )
            if date_match and not data.get("issueDate"):
                data["issueDate"] = date_match.group(1).strip()

            data["provider"] = "Coursera"

        except Exception as e:
            logger.error(f"Coursera extraction error: {e}")
            data["extractionError"] = str(e)

        return data
