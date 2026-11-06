from data_platform.layer2.chunking_embedding.public.v1 import M07CapabilityV1
from data_platform.layer5.management_gateway.layer2_capabilities import project_layer2_capabilities


def test_layer5_projection_is_safe_and_fake_not_ready() -> None:
    projected = project_layer2_capabilities()["modules"]["L2-M07"]
    assert projected["available"] is False
    assert "vector" not in str(projected).lower()
    assert M07CapabilityV1(available=False).final_publication_available is False
