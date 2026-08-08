from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse, Response

from app.models.schemas import HealthResponse, SearchRequest, SearchResponse
from app.config import get_settings
from app.services.agent import ScoutAgent, leads_to_csv, leads_to_json

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        providers={
            "google_places": settings.has_google,
            "serpapi": settings.has_serpapi,
            "openstreetmap": True,
        },
    )


@router.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest) -> SearchResponse:
    agent = ScoutAgent()
    try:
        return await agent.discover(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=502,
            detail=f"Search provider failed: {type(exc).__name__}: {exc}",
        ) from exc


@router.post("/export/csv")
async def export_csv(request: SearchRequest) -> Response:
    agent = ScoutAgent()
    try:
        result = await agent.discover(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    csv_data = leads_to_csv(result.leads)
    filename = f"bizscout_{result.job_id}.csv"
    return Response(
        content=csv_data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/export/json")
async def export_json(request: SearchRequest) -> PlainTextResponse:
    agent = ScoutAgent()
    try:
        result = await agent.discover(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return PlainTextResponse(
        content=leads_to_json(result.leads),
        media_type="application/json; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="bizscout_{result.job_id}.json"'
        },
    )
