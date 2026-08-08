from __future__ import annotations

from urllib.parse import urlparse

import httpx

from app.config import Settings
from app.utils.contacts import extract_emails, extract_phones, normalize_website


async def serpapi_find_email(
    business_name: str,
    city: str,
    website: str | None,
    settings: Settings,
    client: httpx.AsyncClient,
    timeout: float = 25.0,
) -> dict:
    """
    Use SerpAPI Google organic search to find public emails for a business.
    Maps listings rarely include email — this is the main email fill path.
    """
    result: dict = {"email": None, "phone": None, "notes": []}
    if not settings.has_serpapi:
        result["notes"].append("SerpAPI key missing — skipped email search")
        return result

    domain = ""
    if website:
        host = urlparse(normalize_website(website) or "").netloc.lower()
        domain = host[4:] if host.startswith("www.") else host

    queries = [
        f'"{business_name}" {city} email OR "contact@" OR mailto',
        f'"{business_name}" {city} "@gmail.com" OR "@yahoo.com" OR "@outlook.com" contact',
    ]
    if domain:
        queries.insert(0, f'"{business_name}" "@{domain}" OR contact@{domain.split(".")[0]}')

    emails: list[str] = []
    phones: list[str] = []

    for query in queries:
        try:
            resp = await client.get(
                "https://serpapi.com/search.json",
                params={
                    "engine": "google",
                    "q": query,
                    "num": 10,
                    "api_key": settings.serpapi_api_key,
                },
                timeout=timeout,
            )
            if resp.status_code >= 400:
                result["notes"].append(f"SerpAPI email search HTTP {resp.status_code}")
                continue

            data = resp.json()
            chunks: list[str] = []

            # Knowledge graph / answer box sometimes has email
            kg = data.get("knowledge_graph") or {}
            for key in ("email", "contact", "description", "type"):
                val = kg.get(key)
                if isinstance(val, str):
                    chunks.append(val)

            for item in data.get("organic_results") or []:
                chunks.append(item.get("title") or "")
                chunks.append(item.get("snippet") or "")
                chunks.append(item.get("link") or "")
                for ext in (item.get("rich_snippet") or {}).get("top", {}).get("extensions") or []:
                    if isinstance(ext, str):
                        chunks.append(ext)

            for item in data.get("inline_emails") or []:
                if isinstance(item, str):
                    chunks.append(item)
                elif isinstance(item, dict):
                    chunks.append(str(item.get("email") or item))

            blob = "\n".join(chunks)
            emails.extend(extract_emails(blob))
            phones.extend(extract_phones(blob))

            if emails:
                break
        except Exception as exc:  # noqa: BLE001
            result["notes"].append(f"SerpAPI email search failed: {type(exc).__name__}")
            continue

    emails = list(dict.fromkeys(emails))
    phones = list(dict.fromkeys(phones))

    # Prefer email on same domain as website
    if domain and emails:
        same = [e for e in emails if e.endswith("@" + domain) or e.endswith("." + domain)]
        # also subdomain match like mail.domain.com
        same += [e for e in emails if domain in e.split("@", 1)[-1]]
        same = list(dict.fromkeys(same))
        pick = same[0] if same else emails[0]
    else:
        pick = emails[0] if emails else None

    if pick:
        result["email"] = pick
        result["notes"].append("Email found via SerpAPI Google search")
        if len(emails) > 1:
            result["notes"].append(f"Other emails seen: {', '.join(emails[1:4])}")
    else:
        result["notes"].append("No public email found via SerpAPI search")

    if phones and not result.get("phone"):
        result["phone"] = phones[0]

    return result
