import asyncio
from typing import ClassVar

import pytest

from data_platform.layer4_access.m01_unified_access.domain.errors import AccessDenied
from data_platform.layer4_access.m01_unified_access.infrastructure.identity import (
    RequestContextIdentityAdapter,
)


class Principal:
    principal_id = "principal"
    organization_id = "org"
    roles = ("analyst",)
    scopes = ("scope",)


class Request:
    verified_principal = Principal()
    headers: ClassVar[dict[str, str]] = {
        "X-Roles": "admin",
        "X-Organization": "forged",
    }


def test_adapter_uses_only_server_verified_principal() -> None:
    value = asyncio.run(RequestContextIdentityAdapter().verify(Request()))
    assert value.organization_id == "org"
    assert value.roles == ("analyst",)


def test_missing_verified_principal_is_rejected() -> None:
    with pytest.raises(AccessDenied):
        asyncio.run(RequestContextIdentityAdapter().verify(object()))
