from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import get_settings

# Load .env from project root (parent of backend/)
_root = Path(__file__).resolve().parents[2]
load_dotenv(_root / ".env")
load_dotenv()  # also cwd

settings = get_settings()

app = FastAPI(
    title="BizScout API",
    description="Production local-business discovery & contact enrichment agent",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.get("/")
async def root():
    return {
        "name": "BizScout",
        "docs": "/docs",
        "health": "/api/health",
    }
