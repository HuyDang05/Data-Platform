"""Exact snapshot, authorization, filter, and capability bindings."""

from dataclasses import dataclass
from enum import StrEnum

from .values import Classification, SelectorMode, VersionRef, checksum, nonempty


class FilterDimension(StrEnum):
    ASSET = "ASSET"
    DOCUMENT = "DOCUMENT"
    DOCUMENT_TYPE = "DOCUMENT_TYPE"
    CLASSIFICATION = "CLASSIFICATION"
    SOURCE = "SOURCE"
    ROW_POLICY = "ROW_POLICY"
    FIELD = "FIELD"
    PURPOSE = "PURPOSE"


class ProofState(StrEnum):
    SUPPORTED_PRE_RANK = "SUPPORTED_PRE_RANK"
    UNSUPPORTED = "UNSUPPORTED"
    UNPROVEN = "UNPROVEN"
    NOT_READY = "NOT_READY"


@dataclass(frozen=True, slots=True)
class SnapshotBinding:
    mode: SelectorMode
    binding_ref: str
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    receipt_id: str | None = None
    receipt_checksum: str | None = None
    projection_version: int | None = None
    historical_access_reason: str | None = None

    def __post_init__(self) -> None:
        for name in ("binding_ref", "organization_id", "scope_key", "manifest_id"):
            nonempty(getattr(self, name), name)
        if self.manifest_version < 1:
            raise ValueError("manifest_version must be positive")
        checksum(self.manifest_checksum, "manifest_checksum")
        if self.mode is SelectorMode.CURRENT:
            if (
                self.receipt_id is None
                or self.receipt_checksum is None
                or self.projection_version is None
            ):
                raise ValueError("CURRENT requires receipt and projection binding")
            nonempty(self.receipt_id, "receipt_id")
            checksum(self.receipt_checksum, "receipt_checksum")
            if self.projection_version < 1 or self.historical_access_reason is not None:
                raise ValueError("CURRENT projection or history reason is invalid")
        elif self.historical_access_reason is None:
            raise ValueError("PINNED_MANIFEST requires historical access reason")


@dataclass(frozen=True, slots=True)
class AuthorizationContext:
    principal_id: str
    organization_id: str
    roles: tuple[str, ...]
    purpose_code: str
    policy: VersionRef
    permitted_scope_keys: tuple[str, ...]
    obligation_codes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for name in ("principal_id", "organization_id", "purpose_code"):
            nonempty(getattr(self, name), name)
        for name, values in (
            ("roles", self.roles),
            ("permitted_scope_keys", self.permitted_scope_keys),
            ("obligation_codes", self.obligation_codes),
        ):
            if name != "obligation_codes" and not values:
                raise ValueError(f"{name} cannot be empty")
            if len(values) != len(set(values)):
                raise ValueError(f"{name} must be unique")


@dataclass(frozen=True, slots=True)
class EffectiveFilter:
    asset_ids: tuple[str, ...] = ()
    document_ids: tuple[str, ...] = ()
    document_types: tuple[str, ...] = ()
    classifications: tuple[Classification, ...] = ()

    def __post_init__(self) -> None:
        for name in ("asset_ids", "document_ids", "document_types", "classifications"):
            values = getattr(self, name)
            if len(values) != len(set(values)):
                raise ValueError(f"{name} must be unique")

    def allows(
        self,
        *,
        asset_id: str | None,
        document_id: str | None,
        document_type: str | None,
        classification: Classification,
    ) -> bool:
        return (
            (not self.asset_ids or asset_id in self.asset_ids)
            and (not self.document_ids or document_id in self.document_ids)
            and (not self.document_types or document_type in self.document_types)
            and (not self.classifications or classification in self.classifications)
        )


@dataclass(frozen=True, slots=True)
class FilterProof:
    dimension: FilterDimension
    state: ProofState
    producer_contract_checksum: str
    safe_detail_code: str | None = None

    def __post_init__(self) -> None:
        checksum(self.producer_contract_checksum, "producer_contract_checksum")


@dataclass(frozen=True, slots=True)
class FilterCapabilityDecision:
    supported: bool
    blocking_dimensions: tuple[FilterDimension, ...]

    @classmethod
    def evaluate(cls, proofs: tuple[FilterProof, ...]) -> "FilterCapabilityDecision":
        dimensions = [item.dimension for item in proofs]
        if len(dimensions) != len(set(dimensions)):
            raise ValueError("filter proof dimensions must be unique")
        blocking = tuple(
            item.dimension for item in proofs if item.state is not ProofState.SUPPORTED_PRE_RANK
        )
        return cls(not blocking, blocking)


def validate_context(
    organization_id: str,
    authorization: AuthorizationContext,
    binding: SnapshotBinding,
) -> None:
    if (
        organization_id != authorization.organization_id
        or organization_id != binding.organization_id
    ):
        raise ValueError("organization binding differs")
    if binding.scope_key not in authorization.permitted_scope_keys:
        raise ValueError("binding scope is not authorized")


__all__ = [
    "AuthorizationContext",
    "EffectiveFilter",
    "FilterCapabilityDecision",
    "FilterDimension",
    "FilterProof",
    "ProofState",
    "SnapshotBinding",
    "validate_context",
]
