from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings

app = FastAPI(
    title="Travel Verse API",
    summary="Travel Verse mobile and dashboard API",
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
@app.get("/health", tags=["health"], summary="Check API health")
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "travel-verse-api"}


app.include_router(api_router, prefix=settings.api_v1_prefix)
