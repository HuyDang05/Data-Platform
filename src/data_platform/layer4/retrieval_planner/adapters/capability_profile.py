"""Translate approved producer metadata and apply selector/profile gates."""

from ..domain.capabilities import Capability, CapabilityModality, CapabilityState
from ..domain.values import SelectorMode, VersionRef
from ..public.v1.planning import CapabilityProfileV1


def to_capability(
    value: CapabilityProfileV1, *, current_graph_token_compatible: bool = False
) -> Capability:
    selectors = frozenset(SelectorMode(item) for item in value.selector_modes)
    if value.modality == "GRAPH" and not current_graph_token_compatible:
        selectors = selectors - {SelectorMode.CURRENT}
    return Capability(
        scope_key=value.scope_key,
        modality=CapabilityModality(value.modality),
        state=CapabilityState(value.state),
        producer=VersionRef(value.producer.id, value.producer.version, value.producer.checksum),
        supported_dimensions=frozenset(value.supported_filter_dimensions),
        selector_modes=selectors,
        profile_root=value.profile_root,
        model_id=value.model_id,
        model_revision=value.model_revision,
        vocabulary_root=value.vocabulary_root,
        limits=tuple(sorted(value.limits.items())),
        safe_detail_code=value.safe_detail_code,
    )


def to_capabilities(
    values: tuple[CapabilityProfileV1, ...], *, current_graph_token_compatible: bool = False
) -> tuple[Capability, ...]:
    return tuple(
        sorted(
            (
                to_capability(item, current_graph_token_compatible=current_graph_token_compatible)
                for item in values
            ),
            key=lambda item: (item.scope_key, item.modality.value),
        )
    )


__all__ = ["to_capabilities", "to_capability"]
