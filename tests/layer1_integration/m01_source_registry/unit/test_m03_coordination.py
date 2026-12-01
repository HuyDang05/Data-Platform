from data_platform.layer1_integration.m01_source_registry.application.ports.publication import (
    SourcePublicationResult,
)


def test_m03_coordination_result_is_m01_owned_value() -> None:
    assert SourcePublicationResult.__module__.startswith(
        "data_platform.layer1_integration.m01_source_registry.application"
    )
