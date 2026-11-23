"""Status repair and final authority decisions."""

from .values import FinalStatus


def repair_status(
    *,
    denied: bool,
    required_removed: bool,
    optional_removed: bool,
    eligible_count: int,
    search_complete: bool,
) -> FinalStatus:
    if denied:
        return FinalStatus.DENIED
    if required_removed:
        return FinalStatus.INSUFFICIENT
    if optional_removed:
        return FinalStatus.PARTIAL
    if search_complete and eligible_count == 0:
        return FinalStatus.NO_MATCH
    return FinalStatus.ANSWERED


def revalidation_outcome(
    *, policy_state: str, pin_states: tuple[str, ...], attempt_number: int, expired: bool
) -> tuple[str, str]:
    states = {policy_state, *pin_states}
    if expired or states.intersection({"REVOKED", "UNVERIFIABLE"}):
        return "DENY", "AUTHORITY_DENIED"
    if "CHANGED" in states:
        return (
            ("RETRY_WHOLE_REQUEST", "AUTHORITY_CHANGED")
            if attempt_number == 0
            else ("DENY", "RETRY_EXHAUSTED")
        )
    return "RELEASE", "AUTHORITY_STILL_ELIGIBLE"
