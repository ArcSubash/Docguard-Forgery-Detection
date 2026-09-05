"""
Verification page retrieval service.
Fetches official certificate verification pages safely.
"""
import logging
import httpx
from typing import Any, Optional
from .url_security import validate_url_security

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT = 15
MAX_RESPONSE_SIZE = 5 * 1024 * 1024  # 5MB


def retrieve_verification_page(url: str, headers: Optional[dict[str, str]] = None) -> dict[str, Any]:
    """
    Safely retrieve the official verification page.
    Only fetches pages that have already passed URL security validation.
    """
    result: dict[str, Any] = {
        "success": False,
        "content": None,
        "statusCode": None,
        "contentType": None,
        "error": None,
    }

    # Final safety check before fetching
    validation = validate_url_security(url)
    if not validation["safe"]:
        result["error"] = f"URL security check failed: {validation['reason']}"
        return result

    default_headers = {
        "User-Agent": "DocGuard-Verifier/1.0 (Certificate Authenticity Checker)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if headers:
        default_headers.update(headers)

    try:
        with httpx.Client(
            follow_redirects=True,
            timeout=REQUEST_TIMEOUT,
            verify=True,
            max_redirects=5,
        ) as client:
            response = client.get(url, headers=default_headers)
            result["statusCode"] = response.status_code
            result["contentType"] = response.headers.get("content-type", "")

            if response.status_code == 200:
                # Size limit check
                content = response.text
                if len(content) > MAX_RESPONSE_SIZE:
                    content = content[:MAX_RESPONSE_SIZE]

                result["success"] = True
                result["content"] = content
            elif response.status_code == 404:
                result["error"] = "Verification page not found (404). Certificate may not exist in the provider's database."
            elif response.status_code == 403:
                result["error"] = "Access denied (403). The provider may require authentication or block automated access."
            elif response.status_code >= 500:
                result["error"] = f"Provider server error ({response.status_code}). Try again later."
            else:
                result["error"] = f"Unexpected response status: {response.status_code}"

    except httpx.TimeoutException:
        result["error"] = "Request timed out. The verification server did not respond in time."
    except httpx.SSLError as e:
        result["error"] = f"SSL/TLS error: {str(e)}"
    except httpx.ConnectError:
        result["error"] = "Could not connect to the verification server."
    except Exception as e:
        result["error"] = f"Page retrieval error: {str(e)}"

    return result


def get_provider_for_url(url: str, providers_config: list[dict[str, Any]]):
    """
    Return the appropriate provider instance for a given URL.
    Falls back to GenericProvider if no specific provider matches.
    """
    from app.providers.coursera_provider import CourseraProvider
    from app.providers.generic_provider import GenericProvider
    from app.providers.netacad_provider import NetacadProvider

    provider_classes = {
        "coursera": CourseraProvider,
        "cisco_netacad": NetacadProvider,
        "netacad": NetacadProvider,
    }

    # 1. Check explicit provider configs with specialized classes
    for config in providers_config:
        provider_class_name = config.get("providerClass", "").lower()
        provider_name = config.get("name", "").lower()
        provider_cls = provider_classes.get(provider_class_name) or provider_classes.get(provider_name)
        if provider_cls:
            provider_instance = provider_cls()
            if provider_instance.is_supported(url):
                return provider_instance

    # 2. Check dedicated built-in providers directly if URL matches their known patterns
    for provider_cls in [NetacadProvider, CourseraProvider]:
        instance = provider_cls()
        if instance.is_supported(url):
            return instance

    return GenericProvider()


def fetch_and_extract(url: str, providers_config: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Main entry point: retrieve verification page and extract data.
    """
    result: dict[str, Any] = {
        "retrieved": False,
        "name": None,
        "certificateId": None,
        "course": None,
        "issueDate": None,
        "completionDate": None,
        "institution": None,
        "credentialTitle": None,
        "status": None,
        "rawExtracted": {},
        "error": None,
    }

    page = retrieve_verification_page(url)
    if not page["success"]:
        result["error"] = page["error"]
        return result

    provider = get_provider_for_url(url, providers_config)
    logger.info(f"Using provider: {provider.name} for URL: {url}")

    extracted = provider.extract_verification_data(str(page["content"] or ""), url)
    normalized = provider.normalize_retrieved_data(extracted)
    result.update(normalized)

    return result
