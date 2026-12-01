"""Immutable, deterministic connector catalog."""

from __future__ import annotations

from collections.abc import Iterable

from .descriptors import AdapterBinding, AdapterDescriptor, AdapterPin, AdapterStatus, SourceType


class AdapterCatalog:
    def __init__(self, bindings: Iterable[AdapterBinding]) -> None:
        exact: dict[tuple[SourceType, str, str], AdapterBinding] = {}
        identity_checksums: dict[tuple[str, str], str] = {}
        for binding in bindings:
            descriptor = binding.descriptor
            identity = (descriptor.key, descriptor.version)
            known_checksum = identity_checksums.setdefault(identity, descriptor.checksum)
            if known_checksum != descriptor.checksum:
                raise ValueError("conflicting checksum for adapter identity")
            key = (descriptor.source_type, descriptor.key, descriptor.version)
            if key in exact:
                raise ValueError("duplicate adapter descriptor")
            exact[key] = binding
        self._exact = exact

    def select_for_new_config(
        self, source_type: SourceType, required_major: int
    ) -> AdapterDescriptor | None:
        matches = [
            binding.descriptor
            for binding in self._exact.values()
            if binding.descriptor.source_type is source_type
            and binding.descriptor.semantic_version.major == required_major
            and binding.descriptor.status is AdapterStatus.ENABLED
        ]
        if not matches:
            return None
        families = {descriptor.key for descriptor in matches}
        if len(families) != 1:
            raise ValueError("multiple enabled adapter families match selection")
        return max(matches, key=lambda item: item.semantic_version)

    def resolve_exact(self, source_type: SourceType, pin: AdapterPin) -> AdapterBinding | None:
        binding = self._exact.get((source_type, pin.key, pin.version))
        if binding is None or binding.descriptor.checksum != pin.checksum:
            return None
        return binding
