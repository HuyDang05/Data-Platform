"""Run a dependency-free local L5-M01 preview for L5-M02 browser verification."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from fastapi import FastAPI

from data_platform.layer1.connector_adapters.composition import build_connector_catalog_service
from data_platform.layer1.source_registry.infrastructure.credentials import (
    EncryptedFileCredentialVault,
)
from data_platform.layer5.management_gateway.api import (
    create_management_router,
    gateway_error_response,
)
from data_platform.layer5.management_gateway.application import GatewayService, GatewayUnavailable
from data_platform.layer5.management_gateway.wave_a import PersistentWaveAManager

_PREVIEW_ROOT = TemporaryDirectory(prefix="data-platform-l5-preview-")


def create_preview_app() -> FastAPI:
    app = FastAPI(title="L5-M01 Management Gateway Preview")
    root = Path(_PREVIEW_ROOT.name)
    catalog = build_connector_catalog_service({"mongodb", "google-drive"})
    manager = PersistentWaveAManager(catalog, root / "gateway.json")
    app.state.management_gateway = GatewayService(
        catalog,
        manager,
        EncryptedFileCredentialVault(root / "secrets"),
    )
    app.add_exception_handler(GatewayUnavailable, gateway_error_response)  # type: ignore[arg-type]
    app.include_router(create_management_router())
    return app


if __name__ == "__main__":
    uvicorn.run(
        create_preview_app(),
        host="127.0.0.1",
        port=int(os.environ.get("MANAGEMENT_PREVIEW_PORT", "8000")),
        log_level="warning",
    )
