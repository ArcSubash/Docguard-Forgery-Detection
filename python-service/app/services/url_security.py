"""
URL Security Analysis Service.
Implements SSRF protection, domain validation, redirect chain following.
"""
import re
import socket
import ipaddress
import logging
from typing import Optional
import httpx
import tldextract

logger = logging.getLogger(__name__)

# Private/reserved IP ranges to block (SSRF protection)
BLOCKED_IP_RANGES = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),  # Link-local
    ipaddress.ip_network("::1/128"),           # IPv6 loopback
    ipaddress.ip_network("fc00::/7"),          # IPv6 private
    ipaddress.ip_network("0.0.0.0/8"),
    ipaddress.ip_network("100.64.0.0/10"),     # CGNAT
]

BLOCKED_HOSTNAMES = {
    "localhost", "metadata.google.internal",
    "169.254.169.254",  # AWS metadata
    "instance-data", "computeMetadata",
}

MAX_REDIRECTS = 5
REQUEST_TIMEOUT = 10  # seconds

SAFE_SCHEMES = {"https"}  # Only HTTPS allowed for verification


def is_ip_safe(ip_str: str) -> bool:
    """Check if an IP address is not a private/reserved range."""
    try:
        ip = ipaddress.ip_address(ip_str)
        for blocked_range in BLOCKED_IP_RANGES:
            if ip in blocked_range:
                return False
        return True
    except ValueError:
        return False


def is_hostname_safe(hostname: str) -> bool:
    """
    Resolve hostname and check that all IPs are public.
    Blocks localhost, private IPs, and known metadata endpoints.
    """
    hostname_lower = hostname.lower().rstrip(".")

    if hostname_lower in BLOCKED_HOSTNAMES:
        return False

    # Block IP literals directly
    try:
        ip = ipaddress.ip_address(hostname_lower)
        return is_ip_safe(str(ip))
    except ValueError:
        pass  # Not an IP literal, proceed

    # Resolve hostname
    try:
        results = socket.getaddrinfo(hostname_lower, None, socket.AF_UNSPEC)
        for result in results:
            ip_str = result[4][0]
            if not is_ip_safe(ip_str):
                logger.warning(f"Hostname {hostname_lower} resolves to blocked IP: {ip_str}")
                return False
        return True
    except socket.gaierror:
        # Can't resolve — could be offline or non-existent
        return True  # Allow, will fail at request time


def extract_registered_domain(url: str) -> Optional[str]:
    """Use tldextract to get the registered domain (not just TLD)."""
    try:
        ext = tldextract.extract(url)
        if ext.domain and ext.suffix:
            return f"{ext.domain}.{ext.suffix}"
        return None
    except Exception:
        return None


def validate_url_security(url: str) -> dict:
    """
    Validate a URL for security before following it.
    Returns dict with: {safe, reason, scheme, hostname, registered_domain}
    """
    result = {
        "safe": False,
        "reason": None,
        "scheme": None,
        "hostname": None,
        "registeredDomain": None,
    }

    try:
        # Parse URL
        from urllib.parse import urlparse
        parsed = urlparse(url)

        result["scheme"] = parsed.scheme
        result["hostname"] = parsed.hostname
        result["registeredDomain"] = extract_registered_domain(url)

        # Scheme check
        if parsed.scheme not in SAFE_SCHEMES:
            result["reason"] = f"Insecure scheme: {parsed.scheme}. Only HTTPS is allowed for verification."
            return result

        # Hostname required
        if not parsed.hostname:
            result["reason"] = "URL has no hostname."
            return result

        # Hostname safety check (SSRF protection)
        if not is_hostname_safe(parsed.hostname):
            result["reason"] = f"URL hostname resolves to a private/reserved address: {parsed.hostname}"
            return result

        result["safe"] = True
        result["reason"] = "URL passed security validation."

    except Exception as e:
        result["reason"] = f"URL parsing error: {str(e)}"

    return result


def follow_redirects_safely(url: str, trusted_domains: list[str]) -> dict:
    """
    Follow redirect chain safely with SSRF protection at every hop.
    Returns full redirect analysis.
    """
    result = {
        "safe": True,
        "https": False,
        "trustedDomain": False,
        "registeredDomain": None,
        "finalUrl": None,
        "finalDomain": None,
        "redirectCount": 0,
        "redirectChain": [],
        "error": None,
    }

    current_url = url

    # Validate initial URL
    validation = validate_url_security(current_url)
    if not validation["safe"]:
        result["safe"] = False
        result["error"] = validation["reason"]
        return result

    result["https"] = validation["scheme"] == "https"

    try:
        headers = {
            "User-Agent": "DocGuard-Verifier/1.0 (Certificate Authenticity Checker)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

        with httpx.Client(
            follow_redirects=False,
            timeout=REQUEST_TIMEOUT,
            verify=True,
        ) as client:
            redirect_count = 0

            while redirect_count <= MAX_REDIRECTS:
                # Safety check before each request
                hop_validation = validate_url_security(current_url)
                if not hop_validation["safe"]:
                    result["safe"] = False
                    result["error"] = f"Redirect hop failed security check: {hop_validation['reason']}"
                    break

                from urllib.parse import urlparse
                parsed = urlparse(current_url)

                try:
                    response = client.get(current_url, headers=headers)
                except Exception as req_err:
                    result["redirectChain"].append({
                        "url": current_url,
                        "status": None,
                        "domain": parsed.hostname,
                        "error": str(req_err),
                    })
                    result["error"] = f"Request failed: {str(req_err)}"
                    break

                result["redirectChain"].append({
                    "url": current_url,
                    "status": response.status_code,
                    "domain": parsed.hostname,
                })

                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")
                    if not location:
                        break

                    # Handle relative redirects
                    if location.startswith("/"):
                        location = f"{parsed.scheme}://{parsed.netloc}{location}"

                    redirect_count += 1
                    result["redirectCount"] = redirect_count

                    if redirect_count > MAX_REDIRECTS:
                        result["error"] = f"Too many redirects (max {MAX_REDIRECTS})."
                        result["safe"] = False
                        break

                    current_url = location
                else:
                    # Final destination reached
                    result["finalUrl"] = current_url
                    final_parsed = urlparse(current_url)
                    result["finalDomain"] = final_parsed.hostname
                    result["registeredDomain"] = extract_registered_domain(current_url)

                    # Check trusted domain
                    registered = result["registeredDomain"]
                    if registered and trusted_domains:
                        result["trustedDomain"] = registered in [d.lower() for d in trusted_domains]
                    elif not trusted_domains:
                        result["trustedDomain"] = False

                    break

    except Exception as e:
        result["error"] = f"Redirect analysis failed: {str(e)}"
        result["safe"] = False

    return result


def check_trusted_domain(url: str, providers: list[dict]) -> dict:
    """
    Check if a URL's registered domain belongs to any known trusted provider.
    Uses proper domain parsing — NOT naive string matching.
    """
    registered_domain = extract_registered_domain(url)

    for provider in providers:
        for trusted_domain in provider.get("trustedDomains", []):
            if registered_domain and registered_domain.lower() == trusted_domain.lower():
                return {
                    "trusted": True,
                    "providerId": provider.get("id"),
                    "providerName": provider.get("name"),
                    "registeredDomain": registered_domain,
                }

    return {
        "trusted": False,
        "providerId": None,
        "providerName": None,
        "registeredDomain": registered_domain,
    }
