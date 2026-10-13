"""Module-local reviewed `/api/v1` M03 router."""

from fastapi import APIRouter

from .discovery_routes import router as discovery_router
from .manifest_routes import router as manifest_router
from .reference_routes import router as reference_router
from .validation_routes import router as validation_router

router = APIRouter()
router.include_router(validation_router)
router.include_router(discovery_router)
router.include_router(manifest_router)
router.include_router(reference_router)
