import asyncio
import contextlib
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.errors import install_error_handlers
from app.core.observability import RequestMiddleware, configure_error_reports, configure_logging
from app.demo.images import router as demo_images_router


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    jobs = None
    if settings.run_jobs:
        from app.workers.jobs import run_forever

        jobs = asyncio.create_task(run_forever())
    yield
    if jobs is not None:
        jobs.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await jobs


configure_logging()
configure_error_reports()

app = FastAPI(
    title="Travel Verse API",
    summary="Travel Verse mobile and dashboard API",
    version="0.1.0",
    lifespan=lifespan,
)
install_error_handlers(app)
# Request IDs, access logs and request limits; added first so CORS (added next) wraps
# it and its 413/429 answers still carry CORS headers.
app.add_middleware(RequestMiddleware)
# API contract section 1: the web build needs these methods and headers allowed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Idempotency-Key", "X-Request-ID"],
    expose_headers=["Retry-After", "X-Request-ID"],
)


@app.get("/health", tags=["health"], summary="Check API health")
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "travel-verse-api"}


app.include_router(api_router, prefix=settings.api_v1_prefix)
if settings.demo_data:
    app.include_router(demo_images_router)
if settings.file_storage == "local":
    from app.integrations.storage.local import router as local_files_router

    app.include_router(local_files_router)
