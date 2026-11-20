"""Capability-gated Layer 3 composition; Layer 2 publication remains independent."""

from dataclasses import dataclass
from typing import Literal

from sqlalchemy.orm import Session, sessionmaker

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer3.curated_store.composition import (
    CuratedStoreComposition,
    compose_curated_store,
)
from data_platform.layer3.curated_store.ports import ReferenceValidationPort
from data_platform.layer3.materialization import MaterializationRouter
from data_platform.layer3.vector_index.composition import VectorIndexComposition

Layer3Status = Literal["NOT_CONFIGURED", "WAITING_FOR_L3_M04", "AVAILABLE"]


@dataclass(frozen=True, slots=True)
class Layer3Composition:
    status: Layer3Status
    curated_store: CuratedStoreComposition | None = None
    materialization: MaterializationRouter | None = None
    vector_status: Layer3Status = "NOT_CONFIGURED"
    vector_index: VectorIndexComposition | None = None


def _vector_status(
    settings: EnvironmentConfiguration, vector_index: VectorIndexComposition | None
) -> Layer3Status:
    if not settings.enable_layer3_vector_runtime:
        return "NOT_CONFIGURED"
    # M02 needs L3-M04 authority (references, checkpoint, completed receipt); never fabricated.
    return "WAITING_FOR_L3_M04" if vector_index is None else "AVAILABLE"


def build_layer3_composition(
    *,
    settings: EnvironmentConfiguration,
    session_factory: sessionmaker[Session],
    reference_validation: ReferenceValidationPort | None = None,
    cursor_signing_key: bytes | None = None,
    vector_index: VectorIndexComposition | None = None,
) -> Layer3Composition:
    vector_status = _vector_status(settings, vector_index)
    vector = vector_index if vector_status == "AVAILABLE" else None
    if not settings.enable_layer3_curated_runtime:
        return Layer3Composition("NOT_CONFIGURED", vector_status=vector_status, vector_index=vector)
    if reference_validation is None or cursor_signing_key is None:
        return Layer3Composition(
            "WAITING_FOR_L3_M04", vector_status=vector_status, vector_index=vector
        )
    store = compose_curated_store(
        session_factory=session_factory,
        reference_validation=reference_validation,
        cursor_signing_key=cursor_signing_key,
    )
    return Layer3Composition(
        "AVAILABLE",
        store,
        MaterializationRouter(store.write),
        vector_status=vector_status,
        vector_index=vector,
    )


__all__ = ["Layer3Composition", "Layer3Status", "build_layer3_composition"]
