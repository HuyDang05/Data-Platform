"""Provider-neutral executable runtime registry behavior."""

from dataclasses import dataclass
from types import SimpleNamespace

import pytest

from data_platform.layer1_integration.m01_source_registry.infrastructure.credentials import (
    ServiceAccountMaterial,
)
from data_platform.layer1_integration.m02_connector_adapters.application.runtime_registry import (
    ConnectorRuntimeBinding,
    ConnectorRuntimeRegistry,
    ConnectorRuntimeUnavailable,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.descriptors import (
    AdapterCapability,
    AdapterDescriptor,
    AdapterPin,
    AdapterStatus,
    SourceType,
)
from data_platform.layer1_integration.m02_connector_adapters.infrastructure.runtime_factories import (
    GoogleDriveRuntimeFactory,
)


@dataclass
class _Factory:
    value: object

    def create(self, config: object, credential: object) -> object:
        del config, credential
        return self.value


def _binding(*, enabled: bool = True) -> ConnectorRuntimeBinding:
    descriptor = AdapterDescriptor(
        key="google-drive-metadata",
        version="1.0.0",
        source_type=SourceType.GOOGLE_DRIVE,
        checksum="d" * 64,
        status=AdapterStatus.ENABLED,
        capabilities=frozenset(
            {AdapterCapability.VALIDATE_CONNECTION, AdapterCapability.DISCOVER_STRUCTURE}
        ),
        supported_config_versions=frozenset({"1.0"}),
    )
    return ConnectorRuntimeBinding(
        connector_key="google-drive",
        descriptor=descriptor,
        config_schema_version="1.0",
        parse_configuration=lambda body: body,
        resolve_credential=lambda config: config,
        runtime_factory=_Factory(object()),
        policy_version="google-drive-metadata-v1",
        cleanup=lambda runtime: None,
        executable=enabled,
    )


def test_registry_resolves_only_exact_executable_binding() -> None:
    binding = _binding()
    registry = ConnectorRuntimeRegistry((binding,))

    assert registry.for_connector("google-drive") is binding
    assert (
        registry.resolve_exact(
            "google-drive", AdapterPin("google-drive-metadata", "1.0.0", "d" * 64)
        )
        is binding
    )

    with pytest.raises(ConnectorRuntimeUnavailable) as mismatch:
        registry.resolve_exact(
            "google-drive", AdapterPin("google-drive-metadata", "1.0.1", "d" * 64)
        )
    assert mismatch.value.code == "L1-CONNECTOR-NOT-AVAILABLE"


def test_registry_keeps_development_binding_fail_closed() -> None:
    registry = ConnectorRuntimeRegistry((_binding(enabled=False),))

    with pytest.raises(ConnectorRuntimeUnavailable) as unavailable:
        registry.for_connector("google-drive")
    assert unavailable.value.code == "L1-CONNECTOR-NOT-AVAILABLE"


def test_registry_rejects_duplicate_connector_and_adapter_identity() -> None:
    binding = _binding()
    with pytest.raises(ValueError, match="duplicate connector runtime"):
        ConnectorRuntimeRegistry((binding, binding))


def test_google_drive_factory_requires_explicit_injected_development_client() -> None:
    disabled = GoogleDriveRuntimeFactory()
    assert not disabled.available
    with pytest.raises(RuntimeError, match="not configured"):
        disabled.create(object(), object())

    captured: list[tuple[object, object]] = []

    class _Client:
        def __init__(self) -> None:
            self.calls: list[dict[str, object]] = []

        def list_files(self, **kwargs: object) -> dict[str, object]:
            self.calls.append(kwargs)
            return {"files": []}

    built_clients: list[_Client] = []

    def build_client(material: object, config: object) -> _Client:
        captured.append((material, config))
        client = _Client()
        built_clients.append(client)
        return client

    enabled = GoogleDriveRuntimeFactory(build_client)
    config = SimpleNamespace(scope={"root_folder_ids": ["root-a", "root-b"]})
    material = ServiceAccountMaterial("reader@example.test", {"type": "service_account"})
    adapter = enabled.create(config, material)

    assert enabled.available
    assert captured == [(material, config)]
    adapter.discover()
    assert "'root-a' in parents" in built_clients[0].calls[0]["q"]


def test_google_drive_factory_rejects_empty_root_scope() -> None:
    factory = GoogleDriveRuntimeFactory(lambda material, config: object())
    with pytest.raises(ValueError, match="root_folder_ids"):
        factory.create(
            SimpleNamespace(scope={"root_folder_ids": []}),
            ServiceAccountMaterial("reader@example.test", {"type": "service_account"}),
        )
