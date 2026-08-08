from __future__ import annotations

import asyncio
import csv
import io
import json
import uuid
from datetime import datetime, timezone

import httpx

from app.config import Settings, get_settings
from app.models.schemas import (
    BusinessLead,
    SearchProvider,
    SearchRequest,
    SearchResponse,
    SearchSummary,
)
from app.services.providers import (
    build_search_query,
    dedupe_leads,
    search_google_places,
    search_openstreetmap,
    search_serpapi,
)
from app.services.email_finder import serpapi_find_email
from app.services.web_lookup import web_lookup_contacts
from app.utils.contacts import scrape_contact_from_website, normalize_website


class ScoutAgent:
    """Orchestrates discovery + contact enrichment for local businesses."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    def resolve_provider(self, requested: SearchProvider) -> str:
        if requested == SearchProvider.google_places:
            if not self.settings.has_google:
                raise ValueError("GOOGLE_PLACES_API_KEY is not configured")
            return "google_places"
        if requested == SearchProvider.serpapi:
            if not self.settings.has_serpapi:
                raise ValueError("SERPAPI_API_KEY is not configured")
            return "serpapi"
        if requested == SearchProvider.openstreetmap:
            return "openstreetmap"
        # auto: prefer working paid providers; SerpAPI first (more reliable setup)
        if self.settings.has_serpapi:
            return "serpapi"
        if self.settings.has_google:
            return "google_places"
        return "openstreetmap"

    def _provider_chain(self, requested: SearchProvider) -> list[str]:
        """Ordered providers to try (with fallbacks for auto mode)."""
        if requested == SearchProvider.auto:
            chain: list[str] = []
            if self.settings.has_serpapi:
                chain.append("serpapi")
            if self.settings.has_google:
                chain.append("google_places")
            chain.append("openstreetmap")
            return chain
        return [self.resolve_provider(requested)]

    async def _run_provider(
        self,
        provider: str,
        request: SearchRequest,
        client: httpx.AsyncClient,
    ) -> list[BusinessLead]:
        if provider == "google_places":
            return await search_google_places(
                request.business_type,
                request.location,
                self.settings,
                client,
                request.max_results,
            )
        if provider == "serpapi":
            return await search_serpapi(
                request.business_type,
                request.location,
                self.settings,
                client,
                request.max_results,
            )
        return await search_openstreetmap(
            request.business_type,
            request.location,
            self.settings,
            client,
            request.max_results,
        )

    async def discover(self, request: SearchRequest) -> SearchResponse:
        chain = self._provider_chain(request.provider)
        job_id = uuid.uuid4().hex[:12]
        provider_used = chain[0]
        last_error: Exception | None = None
        leads: list[BusinessLead] = []

        async with httpx.AsyncClient(
            headers={"User-Agent": self.settings.user_agent},
            follow_redirects=True,
        ) as client:
            for provider in chain:
                try:
                    leads = await self._run_provider(provider, request, client)
                    provider_used = provider
                    last_error = None
                    break
                except Exception as exc:  # noqa: BLE001
                    last_error = exc
                    continue

            if last_error is not None and not leads:
                raise last_error

            leads = dedupe_leads(leads)

            if request.enrich_contacts:
                leads = await self._enrich_batch(leads, client)

        if request.include_without_website_only:
            leads = [l for l in leads if not l.has_website]

        with_web = [l for l in leads if l.has_website]
        without_web = [l for l in leads if not l.has_website]

        summary = SearchSummary(
            total=len(leads),
            with_website=len(with_web),
            without_website=len(without_web),
            with_phone=sum(1 for l in leads if l.phone),
            with_email=sum(1 for l in leads if l.email),
            provider_used=provider_used,
            query_label=build_search_query(request.business_type, request.location),
        )

        return SearchResponse(
            job_id=job_id,
            status="completed",
            summary=summary,
            leads=leads,
            leads_without_website=without_web,
            leads_with_website=with_web,
        )

    async def _enrich_batch(
        self,
        leads: list[BusinessLead],
        client: httpx.AsyncClient,
    ) -> list[BusinessLead]:
        sem = asyncio.Semaphore(self.settings.max_concurrent_enrichments)

        async def enrich_one(lead: BusinessLead) -> BusinessLead:
            if lead.phone and lead.email:
                return lead

            async with sem:
                # 1) Scrape own website (best quality emails)
                if lead.website:
                    scraped = await scrape_contact_from_website(
                        lead.website,
                        client,
                        timeout=float(self.settings.request_timeout_seconds),
                    )
                    if not lead.email and scraped.get("email"):
                        lead.email = scraped["email"]
                    if not lead.phone and scraped.get("phone"):
                        lead.phone = scraped["phone"]
                    lead.enrichment_notes.extend(scraped.get("notes") or [])
                    lead.has_website = True
                else:
                    lead.enrichment_notes.append(
                        "No website on listing — searching web for contacts"
                    )

                # 2) SerpAPI Google search specifically for email (main fill path)
                if not lead.email and self.settings.has_serpapi:
                    found = await serpapi_find_email(
                        lead.name,
                        lead.city or lead.area or "",
                        lead.website,
                        self.settings,
                        client,
                        timeout=float(self.settings.request_timeout_seconds),
                    )
                    if found.get("email"):
                        lead.email = found["email"]
                    if not lead.phone and found.get("phone"):
                        lead.phone = found["phone"]
                    lead.enrichment_notes.extend(found.get("notes") or [])

                # 3) Free web lookup fallback
                if not lead.email or not lead.phone or not lead.website:
                    looked = await web_lookup_contacts(
                        lead.name,
                        lead.city or "",
                        lead.country or "",
                        client,
                        timeout=float(self.settings.request_timeout_seconds),
                    )
                    if not lead.email and looked.get("email"):
                        lead.email = looked["email"]
                    if not lead.phone and looked.get("phone"):
                        lead.phone = looked["phone"]
                    if not lead.website and looked.get("website"):
                        lead.website = normalize_website(looked["website"])
                        lead.has_website = bool(lead.website)
                    lead.enrichment_notes.extend(looked.get("notes") or [])

            return lead

        return list(await asyncio.gather(*(enrich_one(l) for l in leads)))


def leads_to_csv(leads: list[BusinessLead]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=[
            "name",
            "category",
            "address",
            "city",
            "area",
            "country",
            "phone",
            "email",
            "website",
            "has_website",
            "rating",
            "review_count",
            "maps_url",
            "source",
            "confidence",
        ],
    )
    writer.writeheader()
    for lead in leads:
        writer.writerow(
            {
                "name": lead.name,
                "category": lead.category,
                "address": lead.address,
                "city": lead.city,
                "area": lead.area,
                "country": lead.country,
                "phone": lead.phone or "",
                "email": lead.email or "",
                "website": lead.website or "",
                "has_website": lead.has_website,
                "rating": lead.rating if lead.rating is not None else "",
                "review_count": lead.review_count if lead.review_count is not None else "",
                "maps_url": lead.maps_url or "",
                "source": lead.source,
                "confidence": lead.confidence,
            }
        )
    return buf.getvalue()


def leads_to_json(leads: list[BusinessLead]) -> str:
    payload = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "count": len(leads),
        "leads": [l.model_dump() for l in leads],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)
