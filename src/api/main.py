"""
FastAPI Application - Investigation API Gateway.

Provides REST API for investigation management and webhook handlers for n8n.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.config import settings
from src.observability import initialize_observability

from .routes import investigations, webhooks, health

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.

    Handles startup and shutdown tasks.
    """
    # Startup
    logger.info("[API] Starting Financial Investigation Platform API")

    # Initialize observability
    initialize_observability(
        service_name="financial-investigation-api",
        enable_tracing=getattr(settings, "enable_tracing", True),
        enable_langfuse=True,
        enable_metrics=True,
        metrics_port=getattr(settings, "prometheus_port", 8001),
        log_level=getattr(settings, "log_level", "INFO"),
        log_format=getattr(settings, "log_format", "json"),
    )

    logger.info("[API] Observability initialized")
    logger.info(f"[API] Environment: {getattr(settings, 'environment', 'development')}")

    yield

    # Shutdown
    logger.info("[API] Shutting down Financial Investigation Platform API")


# Create FastAPI app
app = FastAPI(
    title="Financial Investigation Platform API",
    description="REST API for autonomous financial investigation system",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=getattr(settings, "cors_allow_credentials", True),
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception handlers
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler."""
    logger.error(f"[API] Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "message": str(exc),
            "type": type(exc).__name__,
        },
    )


# Include routers
app.include_router(health.router, prefix="/api/v1", tags=["health"])
app.include_router(investigations.router, prefix="/api/v1", tags=["investigations"])
app.include_router(webhooks.router, prefix="/webhooks", tags=["webhooks"])


# Root endpoint
@app.get("/", tags=["root"])
async def root():
    """Root endpoint."""
    return {
        "service": "Financial Investigation Platform API",
        "version": "0.1.0",
        "status": "operational",
        "docs": "/docs",
        "health": "/api/v1/health",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.api.main:app",
        host=getattr(settings, "api_host", "0.0.0.0"),
        port=getattr(settings, "api_port", 8000),
        reload=getattr(settings, "api_reload", True),
        workers=1,  # Use 1 worker for development
    )
