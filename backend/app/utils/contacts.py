from __future__ import annotations

import json
import re
from urllib.parse import urljoin, urlparse, unquote

import httpx
from bs4 import BeautifulSoup

EMAIL_RE = re.compile(
    r"(?:mailto:)?([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})",
    re.I,
)
# info [at] domain.com / info(at)domain.com
OBFUSCATED_EMAIL_RE = re.compile(
    r"([a-zA-Z0-9._%+\-]+)\s*(?:\[|\()?at(?:\]|\))?\s*([a-zA-Z0-9.\-]+)\s*(?:\[|\()?dot(?:\]|\))?\s*([a-zA-Z]{2,})",
    re.I,
)
PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s\-.]?)?(?:\(?\d{2,4}\)?[\s\-.]?)?\d{3,4}[\s\-.]?\d{3,4}",
)
JUNK_EMAIL_DOMAINS = {
    "example.com",
    "sentry.io",
    "wixpress.com",
    "schema.org",
    "googleapis.com",
    "gstatic.com",
    "cloudflare.com",
    "w3.org",
    "jquery.com",
    "github.com",
    "google.com",
    "g.page",
}


def normalize_website(url: str | None) -> str | None:
    if not url:
        return None
    url = url.strip()
    if not url:
        return None
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    parsed = urlparse(url)
    if not parsed.netloc:
        return None
    return url.rstrip("/")


def looks_like_phone(text: str) -> bool:
    digits = re.sub(r"\D", "", text)
    return 7 <= len(digits) <= 15


def clean_phone(text: str) -> str | None:
    if not text:
        return None
    candidate = text.strip()
    if not looks_like_phone(candidate):
        return None
    return re.sub(r"[^\d+()\-\s.]", "", candidate).strip() or None


def is_valid_email(email: str) -> bool:
    email = email.lower().strip().rstrip(".,;:)")
    if "@" not in email or email.endswith((".png", ".jpg", ".gif", ".svg", ".webp", ".js", ".css")):
        return False
    local, domain = email.split("@", 1)
    if not local or not domain or "." not in domain:
        return False
    if domain in JUNK_EMAIL_DOMAINS:
        return False
    if any(
        x in email
        for x in (
            "noreply",
            "no-reply",
            "donotreply",
            "webpack",
            "wix@",
            "sentry",
            "example@",
            "yourname@",
            "email@domain",
            "name@email",
            "user@domain",
        )
    ):
        return False
    return True


def extract_emails(text: str) -> list[str]:
    found: list[str] = []
    for match in EMAIL_RE.finditer(text or ""):
        email = match.group(1).lower().rstrip(".,;:)")
        if is_valid_email(email) and email not in found:
            found.append(email)
    for match in OBFUSCATED_EMAIL_RE.finditer(text or ""):
        email = f"{match.group(1)}@{match.group(2)}.{match.group(3)}".lower()
        if is_valid_email(email) and email not in found:
            found.append(email)
    return found


def extract_phones(text: str, limit: int = 5) -> list[str]:
    found: list[str] = []
    for match in PHONE_RE.finditer(text or ""):
        phone = clean_phone(match.group(0))
        if phone and phone not in found:
            found.append(phone)
        if len(found) >= limit:
            break
    return found


def prefer_domain_email(emails: list[str], website: str | None) -> str | None:
    if not emails:
        return None
    if not website:
        return emails[0]
    host = urlparse(normalize_website(website) or "").netloc.lower()
    host = host[4:] if host.startswith("www.") else host
    if not host:
        return emails[0]
    same = [e for e in emails if host in e.split("@", 1)[-1]]
    return same[0] if same else emails[0]


def _emails_from_json_ld(soup: BeautifulSoup) -> list[str]:
    found: list[str] = []
    for script in soup.select('script[type="application/ld+json"]'):
        raw = script.string or script.get_text() or ""
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            found.extend(extract_emails(raw))
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                for key, val in node.items():
                    if key.lower() in {"email", "contactpoint"} and isinstance(val, str):
                        found.extend(extract_emails(val))
                    elif isinstance(val, (dict, list)):
                        stack.append(val)
            elif isinstance(node, list):
                stack.extend(node)
    return found


CONTACT_PATHS = (
    "/",
    "/contact",
    "/contact-us",
    "/contactus",
    "/contact.html",
    "/about",
    "/about-us",
    "/aboutus",
    "/support",
    "/get-in-touch",
    "/reach-us",
    "/en/contact",
)


async def scrape_contact_from_website(
    website: str,
    client: httpx.AsyncClient,
    timeout: float = 20.0,
) -> dict:
    """Fetch homepage + contact pages and extract email/phone."""
    base = normalize_website(website)
    result = {"email": None, "phone": None, "notes": []}
    if not base:
        result["notes"].append("Invalid website URL")
        return result

    emails: list[str] = []
    phones: list[str] = []

    for path in CONTACT_PATHS:
        url = urljoin(base + "/", path.lstrip("/"))
        try:
            resp = await client.get(
                url,
                timeout=timeout,
                follow_redirects=True,
                headers={
                    "Accept": "text/html,application/xhtml+xml",
                    "User-Agent": (
                        "Mozilla/5.0 (compatible; BizScout/1.0; +https://local.bizscout)"
                    ),
                },
            )
            if resp.status_code >= 400:
                continue
            content_type = resp.headers.get("content-type", "")
            if "html" not in content_type and "text" not in content_type:
                continue
            html = resp.text
            soup = BeautifulSoup(html, "lxml")

            emails.extend(_emails_from_json_ld(soup))

            for a in soup.select("a[href^=mailto]"):
                href = unquote(a.get("href", ""))
                emails.extend(extract_emails(href))
            for a in soup.select("a[href^=tel]"):
                href = a.get("href", "").replace("tel:", "")
                phone = clean_phone(href)
                if phone:
                    phones.append(phone)

            # Keep a copy of raw HTML for mailto patterns before stripping scripts
            emails.extend(extract_emails(html))

            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            text = soup.get_text(" ", strip=True)
            emails.extend(extract_emails(text))
            phones.extend(extract_phones(text))

            if emails:
                break
        except Exception as exc:  # noqa: BLE001
            result["notes"].append(f"Fetch failed for {path}: {type(exc).__name__}")
            continue

    emails = list(dict.fromkeys(emails))
    phones = list(dict.fromkeys(phones))

    if emails:
        result["email"] = prefer_domain_email(emails, base)
        if len(emails) > 1:
            result["notes"].append(f"Additional emails: {', '.join(emails[1:3])}")
        result["notes"].append("Email found on website")
    else:
        result["notes"].append("No email found on website")

    if phones:
        result["phone"] = phones[0]
        if len(phones) > 1:
            result["notes"].append(f"Additional phones: {', '.join(phones[1:3])}")
    elif not result.get("phone"):
        result["notes"].append("No phone found on website")

    return result
