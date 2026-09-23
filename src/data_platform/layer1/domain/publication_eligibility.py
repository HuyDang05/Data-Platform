"""Re-check publication eligibility immediately before catalog write."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.catalog_projection import p1_catalog_mapping_supported
from data_platform.layer1.domain.publication_states import CatalogTrustState


@dataclass(frozen=True, slots=True)
class PublicationEligibilityInput:
    caller_tenant_id: str
    asset_tenant_id: str
    asset_version: int | None
    asset_exists: bool
    trust_state: str
    lifecycle: str
    glossary_approved: bool
    unresolved_security_conflict: bool
    asset_type: str
    mapping_supported: bool
    allow_verified: bool = True
    allow_provisional: bool = False
    existing_catalog_entity: bool = False
    restricted: bool = False


_BLOCKED_LIFECYCLES = frozenset({"ARCHIVED", "BLOCKED"})
_ELIGIBLE_TRUST = frozenset({CatalogTrustState.VERIFIED.value, CatalogTrustState.PROVISIONAL.value})


def assert_publication_eligible(payload: PublicationEligibilityInput) -> None:
    if payload.asset_version is None or payload.asset_version < 1:
        raise PublicationContractError(
            Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE,
            "Publication request must specify a concrete asset_version",
        )
    if payload.caller_tenant_id != payload.asset_tenant_id:
        raise PublicationContractError(
            Layer1V7ErrorCode.TENANT_SCOPE_VIOLATION,
            "Publication is outside the caller tenant",
        )
    if not payload.asset_exists:
        raise PublicationContractError(
            Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND,
            "Asset version was not found",
        )
    if payload.lifecycle in _BLOCKED_LIFECYCLES:
        raise PublicationContractError(
            Layer1V7ErrorCode.ASSET_BLOCKED,
            "Asset is blocked or archived",
        )
    if payload.unresolved_security_conflict:
        raise PublicationContractError(
            Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE,
            "Unresolved security conflict blocks publication",
        )
    if not payload.glossary_approved:
        raise PublicationContractError(
            Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE,
            "Referenced glossary terms are not approved",
        )
    if not payload.mapping_supported or not p1_catalog_mapping_supported(payload.asset_type):
        raise PublicationContractError(
            Layer1V7ErrorCode.CATALOG_MAPPING_UNSUPPORTED,
            "Asset type has no supported catalog mapping",
        )
    trust = payload.trust_state
    if trust == CatalogTrustState.STALE.value:
        if payload.existing_catalog_entity:
            return
        raise PublicationContractError(
            Layer1V7ErrorCode.ASSET_STALE,
            "Stale metadata must not be published as VERIFIED",
        )
    if trust == CatalogTrustState.REJECTED.value:
        raise PublicationContractError(
            Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE,
            "Rejected metadata must not be published as current",
        )
    if trust == CatalogTrustState.PROVISIONAL.value and not payload.allow_provisional:
        raise PublicationContractError(
            Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE,
            "Provisional publication is disabled by policy",
        )
    if trust == CatalogTrustState.PROVISIONAL.value and payload.restricted:
        raise PublicationContractError(
            Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE,
            "Restricted assets must not be published as PROVISIONAL",
        )
    if trust == CatalogTrustState.VERIFIED.value and not payload.allow_verified:
        raise PublicationContractError(
            Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE,
            "Verified publication is disabled by policy",
        )
    if trust not in _ELIGIBLE_TRUST:
        raise PublicationContractError(
            Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE,
            "Trust state is not eligible for publication",
        )


def trust_state_from_annotations(annotations: Sequence[Mapping[str, object]]) -> str:
    if not annotations:
        return CatalogTrustState.PROVISIONAL.value
    statuses = {str(item.get("status", "")).upper() for item in annotations}
    if "REJECTED" in statuses:
        return CatalogTrustState.REJECTED.value
    if "STALE" in statuses or "BLOCKED" in statuses:
        return CatalogTrustState.STALE.value
    if any(
        str(item.get("status", "")).upper() == "VERIFIED" and item.get("effective", True)
        for item in annotations
    ):
        return CatalogTrustState.VERIFIED.value
    return CatalogTrustState.PROVISIONAL.value


def restricted_sensitivity(annotations: Sequence[Mapping[str, object]]) -> bool:
    return any(
        str(item.get("annotation_type") or item.get("claim_type") or "").upper()
        in {"SENSITIVITY", "CLASSIFICATION"}
        and str(item.get("verified_value") or item.get("sensitivity") or "").upper()
        == "RESTRICTED"
        for item in annotations
    )


def glossary_terms_approved(
    annotations: Sequence[Mapping[str, object]], *, required: bool
) -> bool:
    if not required:
        return True
    for item in annotations:
        kind = str(item.get("annotation_type") or item.get("claim_type") or "").upper()
        if kind not in {"GLOSSARY", "GLOSSARY_TERM"}:
            continue
        if item.get("approved") is False:
            return False
        status = str(item.get("glossary_status") or "APPROVED").upper()
        if status not in {"APPROVED", ""}:
            return False
    return True


def unresolved_security_conflict(annotations: Sequence[Mapping[str, object]]) -> bool:
    return any(
        str(item.get("annotation_type") or item.get("claim_type") or "").upper() == "SECURITY"
        and str(item.get("status", "")).upper() in {"CONFLICT", "UNRESOLVED"}
        for item in annotations
    )
