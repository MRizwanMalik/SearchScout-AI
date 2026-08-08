from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class SearchProvider(str, Enum):
    google_places = "google_places"
    serpapi = "serpapi"
    openstreetmap = "openstreetmap"
    auto = "auto"


class LocationQuery(BaseModel):
    country: str = Field(..., min_length=2, examples=["Pakistan"])
    city: str = Field(..., min_length=1, examples=["Lahore"])
    area: str = Field("", examples=["Gulberg"])
    region: str = Field("", description="State/province if useful")


class SearchRequest(BaseModel):
    location: LocationQuery
    business_type: str = Field(..., min_length=2, examples=["dental clinic"])
    max_results: int = Field(40, ge=5, le=100)
    enrich_contacts: bool = True
    provider: SearchProvider = SearchProvider.auto
    include_without_website_only: bool = False


class BusinessLead(BaseModel):
    id: str
    name: str
    category: str = ""
    address: str = ""
    city: str = ""
    area: str = ""
    country: str = ""
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    website: Optional[str] = None
    has_website: bool = False
    rating: Optional[float] = None
    review_count: Optional[int] = None
    maps_url: Optional[str] = None
    source: str = ""
    enrichment_notes: list[str] = Field(default_factory=list)
    confidence: float = Field(0.5, ge=0, le=1)


class SearchSummary(BaseModel):
    total: int
    with_website: int
    without_website: int
    with_phone: int
    with_email: int
    provider_used: str
    query_label: str


class SearchResponse(BaseModel):
    job_id: str
    status: str
    summary: SearchSummary
    leads: list[BusinessLead]
    leads_without_website: list[BusinessLead]
    leads_with_website: list[BusinessLead]


class HealthResponse(BaseModel):
    status: str
    providers: dict[str, bool]
    version: str = "1.0.0"


class ExportFormat(str, Enum):
    csv = "csv"
    json = "json"
