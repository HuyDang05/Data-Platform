"""Run a dependency-free local L5-M01 preview for L5-M02 browser verification."""

from pathlib import Path

import uvicorn
from fastapi import FastAPI

from data_platform.layer1.connector_adapters.application.catalog import ConnectorCatalogService
from data_platform.layer1.connector_adapters.domain.catalog import canonical_connector_catalog
from data_platform.layer5.management_gateway.api import (
    create_management_router,
    gateway_error_response,
)
from data_platform.layer5.management_gateway.application import GatewayService, GatewayUnavailable
from data_platform.layer5.management_gateway.wave_a import PersistentWaveAManager


def create_preview_app() -> FastAPI:
    app = FastAPI(title="L5-M01 Management Gateway Preview")
    catalog = ConnectorCatalogService(canonical_connector_catalog())
    manager = PersistentWaveAManager(catalog, Path("artifacts/l5m02-wave-a-preview.json"))
    app.state.management_gateway = GatewayService(catalog, manager)
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.include_router(create_management_router())
    return app


if __name__ == "__main__":
    uvicorn.run(create_preview_app(), host="127.0.0.1", port=8000, log_level="warning")
