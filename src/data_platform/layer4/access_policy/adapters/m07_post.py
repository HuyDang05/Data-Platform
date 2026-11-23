"""Accepted M07-to-M08 POST boundary validation."""

from data_platform.layer4.context_evidence_composer.public.v1.context import ComposedContextV1

from ..public.v1 import AuthorizedQueryContextV1, RedactionActionV1


def project_m07(
    context: AuthorizedQueryContextV1,
    composed: ComposedContextV1,
    *,
    expected_contract_checksum: str,
) -> tuple[dict[str, object], tuple[RedactionActionV1, ...]]:
    if composed.request_id != context.request_id:
        raise ValueError("M07 request binding mismatch")
    if composed.authorization_context_fingerprint != context.context_fingerprint:
        raise ValueError("M07 authorization binding mismatch")
    if composed.contract_checksum != expected_contract_checksum:
        raise ValueError("M07 contract checksum mismatch")
    targets: dict[str, object] = {
        item.evidence_id: item.model_dump(mode="json") for item in composed.evidence
    }
    targets.update(
        {item.assertion_id: item.model_dump(mode="json") for item in composed.assertions}
    )
    actions = tuple(
        RedactionActionV1(
            target_id=item.target_id,
            pointer=item.json_pointer,
            action="MASK",
            method_ref=item.obligation_code,
            required=True,
        )
        for item in composed.redaction_addresses
    )
    return targets, actions
