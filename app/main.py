"""
TrustCart AI Service - Main FastAPI Application
"""
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from secure import Secure

from app.utils.config import get_settings
from app.utils.logger import logger
from app.routes import analyze, history, health
from app.services.cache import cache_service


settings = get_settings()

# Ensure required directories exist
settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
settings.STATIC_DIR.mkdir(parents=True, exist_ok=True)

# Secure Headers Middleware
secure_headers = Secure()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events
    
    Manages:
    - Cache readiness checks
    - Graceful shutdown
    """
    # Startup
    logger.info("Starting TrustCart AI Service...")
    logger.info(f"Version: {settings.APP_VERSION}")
    logger.info(f"Environment: {'DEBUG' if settings.DEBUG else 'PRODUCTION'}")

    if not settings.is_configured:
        logger.warning("⚠️  OLLAMA_HOST or OLLAMA_MODEL missing - analysis will not work until configured")
    else:
        logger.info("✅ Ollama AI configured at %s with model %s", settings.OLLAMA_HOST, settings.OLLAMA_MODEL)

    # Initialize cache if available
    if cache_service.client:
        try:
            await cache_service.get_analysis("__healthcheck__")
            logger.info("✅ Cache service available")
        except Exception as exc:
            logger.warning(f"⚠️  Cache service not available: {exc}")
    else:
        logger.info("ℹ️  Cache service not configured - skipping")

    yield

    # Shutdown
    logger.info("Shutting down TrustCart AI Service...")
    try:
        await cache_service.close()
        logger.info("Cache service closed")
    except Exception as e:
        logger.error(f"Error closing cache: {e}")
    
    logger.info("ℹ️  Note: Ollama service may still be running. Use './stop.sh' to stop all services.")


# Create FastAPI app
app = FastAPI(
    title="TrustCart AI Service",
    description="AI-powered product review authenticity analyzer",
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None
)

# Static files
if settings.STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=settings.STATIC_DIR), name="static")
else:
    logger.warning(f"Static directory not found: {settings.STATIC_DIR}")

# CORS middleware
# Get allowed origins from settings or use safe default
allowed_origins = os.getenv("ALLOWED_ORIGINS", "").split(",") if os.getenv("ALLOWED_ORIGINS") else ["http://localhost:3000", "http://localhost:8000"]

# If wildcard is used, always disable credentials for safety
if "*" in allowed_origins:
    logger.warning("⚠️  CORS: Wildcard origin detected. Disabling credentials for safety. Configure ALLOWED_ORIGINS explicitly in production.")
    allowed_origins = ["*"]
    allow_creds = False
else:
    allow_creds = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=allow_creds,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)

# Request size limit middleware
@app.middleware("http")
async def request_size_limit_middleware(request: Request, call_next):
    """Limit request body size to prevent DoS"""
    if request.method in ["POST", "PUT", "PATCH"]:
        content_length = request.headers.get("content-length")
        if content_length:
            size_mb = int(content_length) / (1024 * 1024)
            if size_mb > settings.MAX_REQUEST_SIZE_MB:
                return JSONResponse(
                    status_code=413,
                    content={
                        "error": "payload_too_large",
                        "message": f"Request body exceeds {settings.MAX_REQUEST_SIZE_MB}MB limit"
                    }
                )
    response = await call_next(request)
    return response

# Simple per-IP rate limiting for /api/analyze
_rate_limit_state = {}


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """
    Basic in-memory rate limiting for expensive analysis endpoint.
    Not perfect for multi-instance deployments but protects single-node setups.
    """
    from time import time

    path = request.url.path
    if path.startswith("/api/analyze"):
        now = time()
        window = settings.RATE_LIMIT_ANALYZE_WINDOW_SECONDS
        limit = settings.RATE_LIMIT_ANALYZE_MAX_REQUESTS

        client_ip = request.client.host if request.client else "unknown"
        timestamps = _rate_limit_state.get(client_ip, [])
        cutoff = now - window
        # Drop timestamps outside the window
        timestamps = [t for t in timestamps if t >= cutoff]

        if len(timestamps) >= limit:
            return JSONResponse(
                status_code=429,
                content={
                    "error": "rate_limited",
                    "message": "Too many analysis requests from this IP. Please slow down.",
                    "details": {
                        "window_seconds": window,
                        "max_requests": limit,
                    },
                },
            )

        timestamps.append(now)
        _rate_limit_state[client_ip] = timestamps

    response = await call_next(request)
    return response


# Secure Headers Middleware
@app.middleware("http")
async def secure_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    # Use new secure package API (v1.0.1+)
    secure_headers.set_headers(response)
    return response


# Exception handlers
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle HTTP exceptions"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "http_error",
            "message": exc.detail,
            "status_code": exc.status_code
        }
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors"""
    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "message": "Invalid request data",
            "details": exc.errors()
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_error",
            "message": "An unexpected error occurred",
            "details": str(exc) if settings.DEBUG else None
        }
    )


# Include routers
app.include_router(analyze.router, prefix="/api")
app.include_router(history.router, prefix="/api")
app.include_router(health.router, prefix="/api")


# Root endpoint serving the web UI
@app.get("/", response_class=HTMLResponse)
async def root():
    """Serve the TrustCart web interface"""
    index_path = settings.static_index_path
    if index_path.exists():
        return FileResponse(index_path)
    return HTMLResponse(
        "<h1>TrustCart AI Service</h1><p>Static UI not found. Ensure index.html exists in the static directory.</p>",
        status_code=200
    )


@app.get("/favicon.ico")
async def favicon():
    """Serve favicon or return 204 No Content if not found"""
    favicon_path = settings.STATIC_DIR / "favicon.ico"
    if favicon_path.exists():
        return FileResponse(favicon_path)
    # Return 204 No Content to prevent browser errors when favicon doesn't exist
    from fastapi.responses import Response
    return Response(status_code=204)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info"
    )

