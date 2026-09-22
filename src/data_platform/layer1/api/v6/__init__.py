"""Layer 1 v6 HTTP composition package."""

from data_platform.layer1.api.v6.router import mount_layer1_v6_routes, router

__all__ = ("mount_layer1_v6_routes", "router")
