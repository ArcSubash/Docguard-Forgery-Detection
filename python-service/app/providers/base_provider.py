"""
Base verification provider abstraction.
"""
from abc import ABC, abstractmethod
from typing import Any, Optional


class VerificationProvider(ABC):
    """Abstract base class for certificate verification providers."""

    name: str = "base"
    trusted_domains: list[str] = []

    @abstractmethod
    def is_supported(self, url: str) -> bool:
        """Check if this provider handles the given URL."""
        pass

    @abstractmethod
    def extract_verification_data(self, page_content: str, url: str) -> dict[str, Any]:
        """
        Extract certificate data from the official verification page.
        Returns standardized fields dict.
        """
        pass

    def get_request_headers(self) -> dict[str, str]:
        return {
            "User-Agent": "DocGuard-Verifier/1.0 (Certificate Authenticity Checker)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }

    def normalize_retrieved_data(self, data: dict) -> dict:
        """Normalize extracted data to standard field names."""
        return {
            "retrieved": True,
            "name": data.get("name"),
            "certificateId": data.get("certificateId") or data.get("certificate_id"),
            "course": data.get("course") or data.get("title"),
            "issueDate": data.get("issueDate") or data.get("issue_date") or data.get("date"),
            "completionDate": data.get("completionDate"),
            "institution": data.get("institution") or data.get("provider"),
            "credentialTitle": data.get("credentialTitle"),
            "status": data.get("status"),
            "rawExtracted": data,
            "error": None,
        }
