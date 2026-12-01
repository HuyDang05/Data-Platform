"""Module-local reviewed `/api/v1` source registry router."""

from fastapi import APIRouter

from data_platform.layer1_integration.m01_source_registry.api.config_routes import (
    router as config_router,
)
from data_platform.layer1_integration.m01_source_registry.api.lifecycle_routes import (
    router as lifecycle_router,
)
from data_platform.layer1_integration.m01_source_registry.api.source_routes import (
    router as source_router,
)

router = APIRouter()
router.include_router(source_router)
router.include_router(config_router)
router.include_router(lifecycle_router)
