"""
Cisco Networking Academy certificate verification provider.
Uses Playwright headless browser to render the JS SPA and extract data,
with a static HTML fallback for environments without Playwright.
"""
import re
import json
import logging
from typing import Any
from bs4 import BeautifulSoup
from .base_provider import VerificationProvider

logger = logging.getLogger(__name__)

NETACAD_DOMAINS = ["netacad.com", "www.netacad.com"]
NETACAD_URL_PATTERN = re.compile(
    r'netacad\.com/recognitions/verify/([a-zA-Z0-9\-]+)|netacad\.com/.*verify',
    re.IGNORECASE
)


def _fetch_with_playwright(url: str) -> "str | None":
    """
    Use Playwright (headless Chromium) to render the JS SPA and return
    the fully-rendered HTML. Returns None if Playwright is unavailable or fails.
    Executes in a worker thread so it safely runs even when called from an active
    asyncio event loop (such as FastAPI async routes).
    """
    import concurrent.futures

    def _sync_worker(target_url: str) -> "str | None":
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            logger.warning("Playwright not installed — falling back to static fetch")
            return None

        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                ctx = browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/126.0.0.0 Safari/537.36"
                    ),
                    viewport={"width": 1280, "height": 900},
                )
                page = ctx.new_page()
                try:
                    # Use domcontentloaded + wait; networkidle can hang on SPAs
                    page.goto(target_url, wait_until="domcontentloaded", timeout=30_000)

                    # ── Dismiss cookie / consent banners ──────────────────────────
                    COOKIE_SELECTORS = [
                        "#onetrust-accept-btn-handler",
                        "button#onetrust-accept-btn-handler",
                        "[aria-label='Accept All']",
                        "[aria-label='Accept Cookies']",
                        "button:has-text('Accept All')",
                        "button:has-text('Accept Cookies')",
                        "button:has-text('I Accept')",
                        "button:has-text('Accept all')",
                        "button:has-text('Allow all')",
                        "button:has-text('OK')",
                        "[class*='accept'][class*='cookie']",
                        "[class*='consent'] button[class*='accept']",
                        "[id*='cookie-accept']",
                        "[id*='consent-accept']",
                    ]
                    for sel in COOKIE_SELECTORS:
                        try:
                            page.click(sel, timeout=2_500)
                            logger.info(f"Playwright: dismissed cookie consent via {sel!r}")
                            page.wait_for_timeout(600)
                            break
                        except Exception:
                            continue

                    # Wait for the sidebar data to render — try multiple selectors
                    for selector in [
                        "text=/Issued For/i",
                        "text=/Issued Date/i",
                        "text=/VERIFIED/i",
                        "text=/Issued By/i",
                    ]:
                        try:
                            page.wait_for_selector(selector, timeout=20_000)
                            logger.info(f"Playwright: sidebar rendered (matched {selector!r})")
                            break
                        except Exception:
                            continue
                    # Brief extra wait for React to finish rendering values
                    page.wait_for_timeout(2_000)
                except Exception as wait_err:
                    logger.warning(f"Playwright wait incomplete: {wait_err} — capturing partial render")
                html = page.content()
                browser.close()
                return html
        except Exception as e:
            logger.warning(f"Playwright render failed: {e}")
            return None

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_sync_worker, url)
            return future.result(timeout=45)
    except Exception as e:
        logger.warning(f"Playwright execution failed: {e}")
        return None


def _parse_netacad_html(soup: BeautifulSoup) -> dict[str, Any]:
    """
    Parse a BeautifulSoup tree of a rendered Netacad recognition page.
    The page left sidebar shows:
      - Large recipient name heading
      - VERIFIED badge
      - Issued Date: August 27, 2026
      - Issued For: Subash B
      - Issued By: Networking Academy
    The right panel shows the course name as a large h1/h2.

    Extraction strategies (in priority order):
      1. JSON-LD structured data
      2. OpenGraph / meta tags
      3. Label→value DOM walker (primary SPA strategy)
      4. Line-based text parsing (newline-separated)
      5. Regex fallback on space-joined page text
    """
    data: dict[str, Any] = {}
    page_text = soup.get_text(separator=" ", strip=True)

    # ── 1. JSON-LD structured data ─────────────────────────────────────────────
    for script in soup.find_all("script", {"type": "application/ld+json"}):
        try:
            ld = json.loads(script.string or "")
            if isinstance(ld, dict):
                if not data.get("name"):
                    data["name"] = ld.get("name") or ld.get("recipient")
                if not data.get("course"):
                    data["course"] = (
                        ld.get("educationalCredentialAwarded")
                        or ld.get("about")
                        or ld.get("description")
                    )
                if not data.get("issueDate"):
                    data["issueDate"] = ld.get("dateCreated") or ld.get("dateIssued")
                if not data.get("institution"):
                    data["institution"] = ld.get("issuer") or ld.get("creator")
        except Exception:
            pass

    # ── 2. OpenGraph / meta tags ───────────────────────────────────────────────
    og_title = soup.find("meta", {"property": "og:title"})
    if og_title and not data.get("course"):
        raw = og_title.get("content", "").strip()
        data["course"] = raw.split("|")[0].split("-")[0].strip()

    og_desc = soup.find("meta", {"property": "og:description"})
    if og_desc and not data.get("name"):
        desc = og_desc.get("content", "")
        m = re.search(r'^([A-Za-z][A-Za-z\s\.]{1,50}?)\s+(?:earned|completed|received|was awarded)', desc, re.I)
        if m:
            data["name"] = m.group(1).strip()

    # ── 3. Label→value DOM walker (primary SPA strategy) ──────────────────────
    # The Netacad SPA renders labels like "Issued Date", "Issued For", "Issued By"
    # as separate block elements, with the value in the next sibling element.
    LABEL_MAP = {
        "issued date":     "issueDate",
        "issued for":      "name",
        "issued by":       "institution",
        "completion date": "issueDate",
    }
    LABEL_PATTERN = re.compile(r'^(issued\s+(?:date|for|by|on)|completion\s+date)$', re.I)

    def _find_label_values(soup_tree: BeautifulSoup) -> dict[str, str]:
        found: dict[str, str] = {}
        for el in soup_tree.find_all(True):
            el_text = el.get_text(strip=True)
            norm = el_text.lower().strip()
            if norm in LABEL_MAP and LABEL_MAP[norm] not in found:
                key = LABEL_MAP[norm]
                # Strategy A: next sibling element
                sibling = el.find_next_sibling()
                if sibling:
                    val = sibling.get_text(strip=True)
                    if val and not LABEL_PATTERN.match(val):
                        found[key] = val
                        continue
                # Strategy B: parent's next sibling
                parent = el.parent
                if parent:
                    p_sib = parent.find_next_sibling()
                    if p_sib:
                        val = p_sib.get_text(strip=True)
                        if val and not LABEL_PATTERN.match(val):
                            found[key] = val
        return found

    dom_values = _find_label_values(soup)
    for key, val in dom_values.items():
        if val and not data.get(key):
            data[key] = val

    # ── 4. Line-based text strategy ────────────────────────────────────────────
    # Use newline separator so labels and values land on separate lines.
    page_lines = [
        ln.strip()
        for ln in soup.get_text(separator="\n", strip=True).splitlines()
        if ln.strip()
    ]

    def _find_after_label(lines: list, label_re: str) -> "str | None":
        for i, line in enumerate(lines):
            if re.fullmatch(label_re, line, re.I) and i + 1 < len(lines):
                candidate = lines[i + 1].strip()
                # Skip if the next line is itself a label
                if not re.fullmatch(r'issued\s+(?:date|for|by|on)|completion\s+date', candidate, re.I):
                    return candidate
        return None

    if not data.get("issueDate"):
        v = _find_after_label(page_lines, r'issued?\s+date|completion\s+date')
        if v and re.search(r'\d{4}', v):
            data["issueDate"] = v

    if not data.get("name"):
        v = _find_after_label(page_lines, r'issued\s+for')
        if v:
            data["name"] = v

    if not data.get("institution"):
        v = _find_after_label(page_lines, r'issued\s+by')
        if v:
            data["institution"] = v

    # ── 5. Regex fallback on space-joined page text ────────────────────────────

    # Recipient name from "Issued For" label
    if not data.get("name"):
        m = re.search(
            r'issued\s+for\s+([A-Za-z][A-Za-z\s\.]{1,60}?)(?:\s+issued|\s+verified|$)',
            page_text, re.I
        )
        if m:
            data["name"] = m.group(1).strip()

    # Recipient name from big heading directly before "Verified"
    # Constrain to 1–4 words with no navigation/course keywords
    if not data.get("name"):
        m = re.search(
            r'\b([A-Za-z][A-Za-z\s\.]{2,40}?)\s+(?:Verified|✓\s*Verified)\b',
            page_text, re.I
        )
        if m:
            candidate = m.group(1).strip()
            words = candidate.split()
            if 1 <= len(words) <= 4 and not re.search(
                r'\b(cisco|networking|academy|basics|course|menu|sign|log|explore|footer|content|skip|main)\b',
                candidate, re.I
            ):
                data["name"] = candidate

    # Course extraction — three strategies:
    if not data.get("course"):
        # Strategy A: Netacad renders course in a div with class containing 'courseName'
        course_el = soup.find(
            lambda tag: tag.name in ("div", "span", "p", "h1", "h2")
            and any("courseName" in c for c in (tag.get("class") or []))
        )
        if course_el:
            data["course"] = course_el.get_text(strip=True)

    if not data.get("course"):
        # Strategy B: In the page lines, the course title appears right after the
        # institution value (line order: Issued By → institution → course → Description)
        institution_val = data.get("institution", "").strip().lower()
        if institution_val:
            for i, line in enumerate(page_lines):
                if line.strip().lower() == institution_val and i + 1 < len(page_lines):
                    candidate = page_lines[i + 1].strip()
                    # Must not be a label or generic section heading
                    if (
                        candidate
                        and not re.fullmatch(
                            r'issued\s+(?:date|for|by)|description|skills?|outcomes?|cours.*|self.paced',
                            candidate, re.I
                        )
                        and len(candidate) > 3
                    ):
                        data["course"] = candidate
                    break

    if not data.get("course"):
        # Strategy C: h1/h2 scan (last resort)
        recipient_name = data.get("name", "").lower().strip()
        for tag in soup.find_all(["h1", "h2"]):
            txt = tag.get_text(strip=True)
            if not txt or len(txt) <= 3:
                continue
            txt_lower = txt.lower()
            if re.search(
                r'cisco networking academy|sign up|log in|explore|menu|completion certificate|consent manager|cookie',
                txt, re.I
            ):
                continue
            if recipient_name and txt_lower == recipient_name:
                continue
            if re.fullmatch(r'skills?|outcomes?|description|overview|about', txt, re.I):
                continue
            data["course"] = txt
            break


    # Issue date regex fallback
    if not data.get("issueDate"):
        m = re.search(
            r'issued?\s+date\s+([A-Za-z]+\s+\d{1,2},?\s+\d{4}|\d{1,2}\s+[A-Za-z]+\s+\d{4})',
            page_text, re.I
        )
        if m:
            data["issueDate"] = m.group(1).strip()

    if not data.get("issueDate"):
        m = re.search(
            r'completion\s+date\s+([A-Za-z]+\s+\d{1,2},?\s+\d{4}|\d{1,2}\s+[A-Za-z]+\s+\d{4})',
            page_text, re.I
        )
        if m:
            data["issueDate"] = m.group(1).strip()

    # Institution regex fallback — terminate before known course/navigation keywords
    if not data.get("institution"):
        m = re.search(
            r'issued\s+by\s+([A-Za-z][A-Za-z\s]{3,50}?)(?=\s+(?:issued|networking\s+basics|description|course|skills|outcomes)|\s*$)',
            page_text, re.I
        )
        if m:
            data["institution"] = m.group(1).strip()

    return data


class NetacadProvider(VerificationProvider):
    name = "cisco_netacad"
    trusted_domains = NETACAD_DOMAINS

    def is_supported(self, url: str) -> bool:
        return bool(NETACAD_URL_PATTERN.search(url))

    def extract_verification_data(self, page_content: str, url: str) -> dict[str, Any]:
        """
        Parse Cisco Networking Academy verification page.
        Attempts Playwright JS rendering first (full SPA render), then falls
        back to parsing whatever static HTML was fetched by httpx.
        """
        data: dict[str, Any] = {
            "institution": "Cisco Networking Academy",
            "provider": "Cisco Networking Academy",
            "status": "VERIFIED",
        }

        try:
            # Certificate ID is always in the URL — extract it first
            cert_id_match = re.search(r'/verify/([a-zA-Z0-9\-]+)', url, re.IGNORECASE)
            if cert_id_match:
                data["certificateId"] = cert_id_match.group(1).strip()

            # Try Playwright for a fully JS-rendered DOM
            rendered_html = _fetch_with_playwright(url)
            html_to_parse = rendered_html if rendered_html else page_content

            if html_to_parse:
                soup = BeautifulSoup(html_to_parse, "lxml")
                parsed = _parse_netacad_html(soup)
                # Merge extracted fields — don't overwrite institution/status defaults
                for key, val in parsed.items():
                    if val and not data.get(key):
                        data[key] = val

            logger.info(
                "NetAcad extracted: name=%r, course=%r, issueDate=%r, certId=%r",
                data.get("name"), data.get("course"),
                data.get("issueDate"), data.get("certificateId"),
            )

        except Exception as e:
            logger.error(f"NetAcad extraction error: {e}")
            data["extractionError"] = str(e)

        return data
