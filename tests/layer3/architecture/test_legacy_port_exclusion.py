from pathlib import Path

import pytest


@pytest.mark.architecture
def test_m01_never_uses_legacy_raw_layer3_ports_or_private_l2_modules() -> None:
    source = "\n".join(path.read_text() for path in Path("src/data_platform/layer3").rglob("*.py"))
    for forbidden in (
        "Layer3ArtifactPortV1",
        "Layer3ArtifactPortV2",
        "Layer3PublicationV3",
        "layer2_processing",
        "RawEnvelope",
        "raw_object_store",
    ):
        assert forbidden not in source
