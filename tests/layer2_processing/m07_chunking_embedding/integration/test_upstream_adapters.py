from types import SimpleNamespace

from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.upstream import (
    ExactUpstreamAdapter,
)


def test_upstream_adapter_checks_exact_root_and_tenant() -> None:
    request = SimpleNamespace(organization_id="org", root_checksum="root")
    page = SimpleNamespace(organization_id="org", root_checksum="root")
    adapter = ExactUpstreamAdapter(
        SimpleNamespace(read_page=lambda _: page), organization_id="org", expected_root="root"
    )
    assert adapter.read_page(request) is page
