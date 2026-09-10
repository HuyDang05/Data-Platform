"""FastAPI process shell for foundation-owned HTTP adapters."""

from __future__ import annotations

from fastapi import FastAPI
from starlette.types import Lifespan


def create_app(*, lifespan: Lifespan[FastAPI] | None = None) -> FastAPI:
    """Create an endpoint-free API shell; story routes are registered by later phases."""
    return FastAPI(
        title="KLTN Data Platform",
        version="0.1.0",
        docs_url="/docs",
        openapi_url="/openapi.json",
        redoc_url=None,
        lifespan=lifespan,
    )
