"""Safe reference-only status creation."""

from data_platform.layer2.cleaning_normalization.ports import StatusIntent


def safe_status_payload(intent: StatusIntent) -> bytes:
    fields = (
        intent.organization_id,
        str(intent.command_id),
        intent.state,
        intent.reason_code or "",
        str(intent.checkpoint_reference_id or ""),
        str(intent.output_reference_id or ""),
        intent.effect_receipt_id or "",
    )
    return "|".join(fields).encode("ascii")


__all__ = ["safe_status_payload"]
