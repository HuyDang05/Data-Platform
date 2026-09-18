"""Tenant-scoped v3 source registry endpoints, populated by later F003 stories."""

from fastapi import APIRouter

router = APIRouter(prefix="/sources", tags=["Sources v3"])
