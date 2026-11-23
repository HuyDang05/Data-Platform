"""L4-M08 access policy enforcement owning module."""

from .composition import AccessPolicyFacade, build_access_policy

__all__ = ["AccessPolicyFacade", "build_access_policy"]
