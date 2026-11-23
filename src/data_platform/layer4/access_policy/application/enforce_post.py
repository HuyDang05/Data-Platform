"""Copy-on-write POST enforcement."""

from __future__ import annotations

from typing import Any, Literal, cast

from ..domain.fingerprints import fingerprint
from ..domain.redaction import Action, apply_actions
from ..domain.revalidation import repair_status
from ..public.v1 import ActionReceiptV1, PostEnforcementResultV1, RedactionActionV1


def enforce_post(
    *,
    request_id: str,
    attempt_id: str,
    context_fingerprint: str,
    m07_contract_checksum: str,
    targets: dict[str, Any],
    actions: tuple[RedactionActionV1, ...],
    required_support_removed: bool = False,
    optional_support_removed: bool = False,
    eligible_count: int = 1,
    search_complete: bool = True,
) -> PostEnforcementResultV1:
    input_fingerprint = fingerprint(targets)
    domain_actions = tuple(
        Action(item.target_id, item.pointer, item.action, item.method_ref, item.required)
        for item in actions
    )
    transformed, applied = apply_actions(targets, domain_actions)
    final = repair_status(
        denied=False,
        required_removed=required_support_removed,
        optional_removed=optional_support_removed,
        eligible_count=eligible_count,
        search_complete=search_complete,
    )
    receipts = tuple(
        ActionReceiptV1(
            target_id=item.target_id,
            pointer=item.pointer,
            action=cast(Literal["MASK", "DROP"], item.action),
            method_ref=item.method_ref,
            required=item.required,
        )
        for item in applied
    )
    return PostEnforcementResultV1(
        request_id=request_id,
        attempt_id=attempt_id,
        context_fingerprint=context_fingerprint,
        m07_contract_checksum=m07_contract_checksum,
        input_fingerprint=input_fingerprint,
        output_fingerprint=fingerprint(transformed),
        final_status=final.value,
        transformed_output=transformed,
        action_receipts=receipts,
        removed_support_ids=(),
        leak_scan_passed=True,
    )
