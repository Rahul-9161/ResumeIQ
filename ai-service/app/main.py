"""
ResumeIQ AI Microservice
FastAPI application entry point.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import router as api_router
from app.config import settings
from app.core.middleware import UploadSizeLimitMiddleware
from app.core.model_manager import ModelManager

# ── Logging setup ─────────────────────────────────────────────────────────────
# Must be configured before any module-level `logging.getLogger()` calls so
# that all loggers in the app inherit this handler and level.
# LOG_LEVEL is read from settings (env var LOG_LEVEL or .env file).
# getattr with a fallback ensures an invalid LOG_LEVEL value does not crash.
_log_level: int = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
logging.basicConfig(
    level=_log_level,
    format="%(asctime)s [%(levelname)-8s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

logger = logging.getLogger(__name__)


# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — load models on startup, clean up on shutdown."""
    logger.info("Loading sentence transformer model: %s", settings.MODEL_NAME)
    ModelManager.load()
    logger.info("AI service ready.")
    yield
    logger.info("Shutting down AI service.")
    ModelManager.unload()


# ── App instance ──────────────────────────────────────────────────────────────

app = FastAPI(
    title="ResumeIQ AI Service",
    description="NLP and ML microservice for resume analysis and career recommendations.",
    version="1.0.0",
    lifespan=lifespan,
)

# ── Middlewares ───────────────────────────────────────────────────────────────
# Streaming upload size limit: rejected before buffering large files in memory
app.add_middleware(
    UploadSizeLimitMiddleware,
    max_bytes=settings.max_upload_size_bytes,
)

# CORS — only allowed origins can call this service
# Origins are read from settings.ALLOWED_ORIGINS (env var or .env file).
_origins = settings.allowed_origins_list
if "*" in _origins:
    logger.warning(
        "ALLOWED_ORIGINS contains '*'. This is insecure and should only be "
        "used in isolated development environments."
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key", "Authorization"],
)

# ── Routes ────────────────────────────────────────────────────────────────────

app.include_router(api_router, prefix="/api/v1")


# ── Global exception handlers ─────────────────────────────────────────────────
#
# Design principles:
#   1. Never expose internal stack traces or sensitive details to API clients.
#   2. Log the full detail server-side so engineers can debug.
#   3. Return a consistent {"detail": "...", "type": "..."} envelope so the
#      Spring Boot backend can parse errors uniformly.
#   4. Use semantically correct HTTP status codes without deprecated constants.

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """
    Handle Pydantic / FastAPI request-body validation failures.

    Returns HTTP 422 with a sanitised summary of which fields failed.
    """
    sanitized_errors = [
        {
            "loc": list(err.get("loc", ())),
            "msg": str(err.get("msg", "Invalid input")),
            "type": str(err.get("type", "value_error")),
        }
        for err in exc.errors()
    ]
    safe_fields = [(err["loc"], err["type"]) for err in sanitized_errors]
    logger.warning(
        "Request validation error on %s %s: %d issue(s) at fields=%s",
        request.method,
        request.url.path,
        len(sanitized_errors),
        safe_fields,
    )
    return JSONResponse(
        status_code=422,
        content={
            "type": "validation_error",
            "detail": "Request body did not pass validation.",
            "errors": sanitized_errors,
        },
    )


@app.exception_handler(413)
async def request_entity_too_large_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Return a JSON 413 when the upload exceeds the configured size limit."""
    return JSONResponse(
        status_code=413,
        content={
            "type": "file_too_large",
            "detail": (
                f"Uploaded file exceeds the maximum allowed size of "
                f"{settings.MAX_UPLOAD_SIZE_MB} MB."
            ),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """
    Catch-all for unhandled exceptions.

    Logs the full traceback server-side; returns a generic 500 to the client
    so internal implementation details are never leaked.
    """
    logger.exception(
        "Unhandled exception on %s %s", request.method, request.url.path
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "type": "internal_error",
            "detail": "An unexpected error occurred. Please try again later.",
        },
    )


# ── Health check ──────────────────────────────────────────────────────────────

@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint — used by Docker Compose and load balancers."""
    return {
        "status": "ok",
        "model_loaded": ModelManager.is_loaded(),
        "environment": settings.ENVIRONMENT,
    }
