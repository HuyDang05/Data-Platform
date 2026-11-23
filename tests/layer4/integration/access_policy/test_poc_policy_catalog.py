import asyncio

from tests.layer4.access_policy_support import snapshot

from data_platform.layer4.access_policy.adapters import PocPolicyCatalog


def test_catalog_is_fixture_scoped_and_has_no_stale_fallback() -> None:
    catalog = PocPolicyCatalog((snapshot(),))
    assert asyncio.run(catalog.read_active("org-a")) is not None
    assert asyncio.run(catalog.read_active("missing")) is None
    assert asyncio.run(catalog.observe("missing"))[2] == "UNVERIFIABLE"
    assert not hasattr(catalog, "write")
