from __future__ import annotations

import hashlib
import re
from typing import Any
import httpx

from app.config import Settings
from app.models.schemas import BusinessLead, LocationQuery
from app.utils.contacts import normalize_website


def make_lead_id(*parts: str) -> str:
    raw = "|".join(p.strip().lower() for p in parts if p)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def location_label(loc: LocationQuery) -> str:
    bits = [b for b in [loc.area, loc.city, loc.region, loc.country] if b]
    return ", ".join(bits)


def build_search_query(business_type: str, loc: LocationQuery) -> str:
    return f"{business_type} in {location_label(loc)}"


# ---------------------------------------------------------------------------
# Google Places (New) Text Search
# ---------------------------------------------------------------------------

async def search_google_places(
    business_type: str,
    loc: LocationQuery,
    settings: Settings,
    client: httpx.AsyncClient,
    max_results: int = 40,
) -> list[BusinessLead]:
    api_key = settings.google_places_api_key
    query = build_search_query(business_type, loc)
    url = "https://places.googleapis.com/v1/places:searchText"
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": (
            "places.id,places.displayName,places.formattedAddress,"
            "places.nationalPhoneNumber,places.internationalPhoneNumber,"
            "places.websiteUri,places.location,places.rating,"
            "places.userRatingCount,places.googleMapsUri,places.types"
        ),
    }

    leads: list[BusinessLead] = []
    page_token: str | None = None

    while len(leads) < max_results:
        body: dict[str, Any] = {"textQuery": query, "pageSize": min(20, max_results - len(leads))}
        if page_token:
            body["pageToken"] = page_token

        resp = await client.post(url, headers=headers, json=body, timeout=settings.request_timeout_seconds)
        resp.raise_for_status()
        data = resp.json()
        places = data.get("places") or []

        for place in places:
            name = (place.get("displayName") or {}).get("text") or "Unknown"
            website = normalize_website(place.get("websiteUri"))
            phone = place.get("nationalPhoneNumber") or place.get("internationalPhoneNumber")
            types = place.get("types") or []
            category = types[0].replace("_", " ") if types else business_type
            loc_data = place.get("location") or {}
            address = place.get("formattedAddress") or ""
            lead = BusinessLead(
                id=make_lead_id(name, address, website or ""),
                name=name,
                category=category,
                address=address,
                city=loc.city,
                area=loc.area,
                country=loc.country,
                latitude=loc_data.get("latitude"),
                longitude=loc_data.get("longitude"),
                phone=phone,
                website=website,
                has_website=bool(website),
                rating=place.get("rating"),
                review_count=place.get("userRatingCount"),
                maps_url=place.get("googleMapsUri"),
                source="google_places",
                confidence=0.9,
            )
            leads.append(lead)
            if len(leads) >= max_results:
                break

        page_token = data.get("nextPageToken")
        if not page_token or not places:
            break

    return leads


# ---------------------------------------------------------------------------
# SerpAPI Google Maps
# ---------------------------------------------------------------------------

async def search_serpapi(
    business_type: str,
    loc: LocationQuery,
    settings: Settings,
    client: httpx.AsyncClient,
    max_results: int = 40,
) -> list[BusinessLead]:
    query = build_search_query(business_type, loc)
    leads: list[BusinessLead] = []
    start = 0

    while len(leads) < max_results:
        params = {
            "engine": "google_maps",
            "q": query,
            "type": "search",
            "api_key": settings.serpapi_api_key,
            "start": start,
        }
        resp = await client.get(
            "https://serpapi.com/search.json",
            params=params,
            timeout=settings.request_timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        results = data.get("local_results") or []

        for item in results:
            name = item.get("title") or "Unknown"
            website = normalize_website(item.get("website"))
            phone = item.get("phone")
            address = item.get("address") or ""
            gps = item.get("gps_coordinates") or {}
            lead = BusinessLead(
                id=make_lead_id(name, address, website or ""),
                name=name,
                category=item.get("type") or business_type,
                address=address,
                city=loc.city,
                area=loc.area,
                country=loc.country,
                latitude=gps.get("latitude"),
                longitude=gps.get("longitude"),
                phone=phone,
                website=website,
                has_website=bool(website),
                rating=item.get("rating"),
                review_count=item.get("reviews"),
                maps_url=item.get("link") or item.get("place_id_search"),
                source="serpapi",
                confidence=0.85,
            )
            leads.append(lead)
            if len(leads) >= max_results:
                break

        if not results or len(results) < 20:
            break
        start += 20

    return leads


# ---------------------------------------------------------------------------
# OpenStreetMap Nominatim + Overpass (free fallback)
# ---------------------------------------------------------------------------

OSM_AMENITY_HINTS: dict[str, list[str]] = {
    "restaurant": ["amenity=restaurant"],
    "cafe": ["amenity=cafe"],
    "coffee": ["amenity=cafe"],
    "hotel": ["tourism=hotel"],
    "pharmacy": ["amenity=pharmacy"],
    "hospital": ["amenity=hospital"],
    "clinic": ["amenity=clinic", "healthcare=clinic"],
    "dental": ["amenity=dentist", "healthcare=dentist"],
    "dentist": ["amenity=dentist"],
    "gym": ["leisure=fitness_centre"],
    "salon": ["shop=hairdresser", "shop=beauty"],
    "barber": ["shop=hairdresser"],
    "bakery": ["shop=bakery"],
    "supermarket": ["shop=supermarket"],
    "grocery": ["shop=convenience", "shop=supermarket"],
    "school": ["amenity=school"],
    "bank": ["amenity=bank"],
    "atm": ["amenity=atm"],
    "lawyer": ["office=lawyer"],
    "attorney": ["office=lawyer"],
    "accountant": ["office=accountant"],
    "real estate": ["office=estate_agent"],
    "car repair": ["shop=car_repair"],
    "garage": ["shop=car_repair"],
    "pet": ["shop=pet"],
    "vet": ["amenity=veterinary"],
    "electronics": ["shop=electronics"],
    "furniture": ["shop=furniture"],
    "clothing": ["shop=clothes"],
    "mosque": ["amenity=place_of_worship"],
}


def _osm_filters(business_type: str) -> list[str]:
    key = business_type.lower().strip()
    for hint, filters in OSM_AMENITY_HINTS.items():
        if hint in key:
            return filters
    # Generic shop / office name search via Nominatim only
    return []


async def geocode_location(
    loc: LocationQuery,
    client: httpx.AsyncClient,
    user_agent: str,
) -> tuple[float, float, float] | None:
    """Return (lat, lon, radius_m) or None."""
    q = location_label(loc)
    resp = await client.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": q, "format": "json", "limit": 1},
        headers={"User-Agent": user_agent},
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data:
        return None
    item = data[0]
    lat = float(item["lat"])
    lon = float(item["lon"])
    # tighter radius when area is specified
    radius = 3500 if loc.area else 8000
    return lat, lon, radius


async def search_openstreetmap(
    business_type: str,
    loc: LocationQuery,
    settings: Settings,
    client: httpx.AsyncClient,
    max_results: int = 40,
) -> list[BusinessLead]:
    geo = await geocode_location(loc, client, settings.user_agent)
    if not geo:
        return []

    lat, lon, radius = geo
    filters = _osm_filters(business_type)
    leads: list[BusinessLead] = []

    if filters:
        around_clauses = "\n".join(
            f'  node[{f}](around:{int(radius)},{lat},{lon});\n'
            f'  way[{f}](around:{int(radius)},{lat},{lon});'
            for f in filters
        )
        query = f"""
[out:json][timeout:45];
(
{around_clauses}
);
out center {max_results};
"""
        resp = await client.post(
            "https://overpass-api.de/api/interpreter",
            data={"data": query},
            headers={"User-Agent": settings.user_agent},
            timeout=50,
        )
        resp.raise_for_status()
        elements = resp.json().get("elements") or []

        for el in elements:
            tags = el.get("tags") or {}
            name = tags.get("name")
            if not name:
                continue
            website = normalize_website(
                tags.get("website") or tags.get("contact:website") or tags.get("url")
            )
            phone = tags.get("phone") or tags.get("contact:phone") or tags.get("mobile")
            email = tags.get("email") or tags.get("contact:email")
            address_parts = [
                tags.get("addr:housenumber"),
                tags.get("addr:street"),
                tags.get("addr:suburb") or tags.get("addr:neighbourhood"),
                tags.get("addr:city") or loc.city,
            ]
            address = ", ".join(p for p in address_parts if p)
            el_lat = el.get("lat") or (el.get("center") or {}).get("lat")
            el_lon = el.get("lon") or (el.get("center") or {}).get("lon")
            osm_type = el.get("type", "node")
            osm_id = el.get("id")
            maps_url = f"https://www.openstreetmap.org/{osm_type}/{osm_id}" if osm_id else None

            leads.append(
                BusinessLead(
                    id=make_lead_id(name, address, str(osm_id or "")),
                    name=name,
                    category=business_type,
                    address=address,
                    city=loc.city,
                    area=loc.area or tags.get("addr:suburb") or "",
                    country=loc.country,
                    latitude=el_lat,
                    longitude=el_lon,
                    phone=phone,
                    email=email,
                    website=website,
                    has_website=bool(website),
                    maps_url=maps_url,
                    source="openstreetmap",
                    confidence=0.65,
                )
            )
            if len(leads) >= max_results:
                break
        return leads

    # Nominatim free-text fallback when no amenity mapping
    q = f"{business_type} {location_label(loc)}"
    resp = await client.get(
        "https://nominatim.openstreetmap.org/search",
        params={
            "q": q,
            "format": "json",
            "addressdetails": 1,
            "extratags": 1,
            "limit": max_results,
        },
        headers={"User-Agent": settings.user_agent},
        timeout=25,
    )
    resp.raise_for_status()
    for item in resp.json():
        name = item.get("display_name", "").split(",")[0].strip() or "Unknown"
        extratags = item.get("extratags") or {}
        website = normalize_website(extratags.get("website") or extratags.get("url"))
        phone = extratags.get("phone") or extratags.get("contact:phone")
        email = extratags.get("email")
        address = item.get("display_name") or ""
        leads.append(
            BusinessLead(
                id=make_lead_id(name, address, item.get("osm_id", "")),
                name=name,
                category=business_type,
                address=address,
                city=loc.city,
                area=loc.area,
                country=loc.country,
                latitude=float(item["lat"]) if item.get("lat") else None,
                longitude=float(item["lon"]) if item.get("lon") else None,
                phone=phone,
                email=email,
                website=website,
                has_website=bool(website),
                maps_url=f"https://www.openstreetmap.org/{item.get('osm_type')}/{item.get('osm_id')}",
                source="openstreetmap",
                confidence=0.55,
            )
        )
    return leads


def dedupe_leads(leads: list[BusinessLead]) -> list[BusinessLead]:
    seen: set[str] = set()
    out: list[BusinessLead] = []
    for lead in leads:
        key = re.sub(r"\W+", "", f"{lead.name}{lead.address}".lower())
        if key in seen:
            continue
        seen.add(key)
        out.append(lead)
    return out
