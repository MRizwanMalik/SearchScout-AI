from __future__ import annotations

import httpx
from bs4 import BeautifulSoup

from app.utils.contacts import extract_emails, extract_phones

DDG_HTML = "https://html.duckduckgo.com/html/"


async def web_lookup_contacts(
    business_name: str,
    city: str,
    country: str,
    client: httpx.AsyncClient,
    timeout: float = 20.0,
) -> dict:
    """
    Best-effort public web lookup for phone/email when directory data is thin.
    Uses DuckDuckGo HTML results snippets (no API key).
    """
    result: dict = {"email": None, "phone": None, "website": None, "notes": []}
    query = f'"{business_name}" {city} {country} phone OR email OR contact OR website'
    try:
        resp = await client.post(
            DDG_HTML,
            data={"q": query},
            headers={
                "User-Agent": "BizScout/1.0",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            timeout=timeout,
            follow_redirects=True,
        )
        if resp.status_code >= 400:
            result["notes"].append(f"Web lookup HTTP {resp.status_code}")
            return result

        soup = BeautifulSoup(resp.text, "lxml")
        snippets: list[str] = []
        for block in soup.select(".result__snippet, .result__a"):
            snippets.append(block.get_text(" ", strip=True))
            href = block.get("href")
            if href and href.startswith("http") and not result["website"]:
                # Skip DDG redirector noise
                if "duckduckgo.com" not in href:
                    result["website"] = href

        blob = " ".join(snippets)
        emails = extract_emails(blob)
        phones = extract_phones(blob)

        if emails:
            result["email"] = emails[0]
        if phones:
            result["phone"] = phones[0]
        if not emails and not phones:
            result["notes"].append("Web lookup found no clear contact in snippets")
        else:
            result["notes"].append("Contacts filled via public web lookup")
    except Exception as exc:  # noqa: BLE001
        result["notes"].append(f"Web lookup failed: {type(exc).__name__}")

    return result
