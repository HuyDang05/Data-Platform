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


@dataclass(frozen=True, slots=True)
class Layer3Composition:
    status: Literal["NOT_CONFIGURED", "WAITING_FOR_L3_M04", "AVAILABLE"]
    curated_store: CuratedStoreComposition | None = None
    materialization: MaterializationRouter | None = None


def build_layer3_composition(
    *,
    settings: EnvironmentConfiguration,
    session_factory: sessionmaker[Session],
    reference_validation: ReferenceValidationPort | None = None,
    cursor_signing_key: bytes | None = None,
) -> Layer3Composition:
    if not settings.enable_layer3_curated_runtime:
        return Layer3Composition("NOT_CONFIGURED")
    if reference_validation is None or cursor_signing_key is None:
        return Layer3Composition("WAITING_FOR_L3_M04")
    store = compose_curated_store(
        session_factory=session_factory,
        reference_validation=reference_validation,
        cursor_signing_key=cursor_signing_key,
    )
    return Layer3Composition("AVAILABLE", store, MaterializationRouter(store.write))


__all__ = ["Layer3Composition", "build_layer3_composition"]
