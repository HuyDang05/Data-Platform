"""Browser-safe L5-M01 management gateway."""

from data_platform.layer5_management.m01_management_gateway.common.application import GatewayService
from data_platform.layer5_management.m01_management_gateway.pipeline.layer2_capabilities import (
    project_layer2_capabilities,
)

from .api import create_management_router

__all__ = ["GatewayService", "create_management_router", "project_layer2_capabilities"]
