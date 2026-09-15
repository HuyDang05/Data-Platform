"""Layer 1 v2 HTTP composition package."""

from data_platform.layer1.api.v2.router import mount_layer1_v2_routes, router

__all__ = ("mount_layer1_v2_routes", "router")
