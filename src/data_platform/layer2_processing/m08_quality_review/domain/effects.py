"""Owner effect transitions and exact receipt semantics."""

from dataclasses import dataclass, replace
from enum import StrEnum

from .errors import PublicationIntegrityError


class EffectState(StrEnum):
    PENDING = "PENDING"
    APPLIED = "APPLIED"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class OwnerReceipt:
    outcome_id: str
    old_target_id: str
    result_id: str | None
    input_binding_hash: str
    result_checksum: str
    application_state: str


@dataclass(frozen=True, slots=True)
class OutcomeEffect:
    outcome_id: str
    target_id: str
    input_binding_hash: str
    state: EffectState = EffectState.PENDING
    receipt: OwnerReceipt | None = None
    failure_code: str | None = None

    def reconcile(self, receipt: OwnerReceipt) -> "OutcomeEffect":
        if (
            receipt.outcome_id != self.outcome_id
            or receipt.old_target_id != self.target_id
            or receipt.input_binding_hash != self.input_binding_hash
        ):
            raise PublicationIntegrityError("owner receipt binding mismatch")
        if receipt.application_state in {"APPLIED", "DUPLICATE_REUSED"}:
            return replace(self, state=EffectState.APPLIED, receipt=receipt)
        return replace(
            self, state=EffectState.FAILED, receipt=receipt, failure_code=receipt.application_state
        )


__all__ = ["EffectState", "OutcomeEffect", "OwnerReceipt"]
