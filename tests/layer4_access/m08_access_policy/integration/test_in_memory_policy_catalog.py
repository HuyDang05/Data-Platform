import asyncio

from data_platform.layer4_access.m08_access_policy.infrastructure import InMemoryPolicyCatalog
from tests.layer4_access.support.access_policy_support import snapshot


def test_catalog_is_fixture_scoped_and_has_no_stale_fallback() -> None:
    catalog = InMemoryPolicyCatalog((snapshot(),))
    assert asyncio.run(catalog.read_active("org-a")) is not None
    assert asyncio.run(catalog.read_active("missing")) is None
    assert asyncio.run(catalog.observe("missing"))[2] == "UNVERIFIABLE"
    assert not hasattr(catalog, "write")
