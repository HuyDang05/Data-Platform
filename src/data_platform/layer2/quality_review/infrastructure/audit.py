SENSITIVE_KEYS = frozenset({"body", "vector", "secret", "credential", "pii", "raw_payload"})


def safe_audit(
    action: str, target_id: str, reason_code: str, metadata: dict[str, object] | None = None
) -> dict[str, object]:
    values = metadata or {}
    if SENSITIVE_KEYS & values.keys():
        raise ValueError("sensitive audit payload is forbidden")
    return {
        "action": action,
        "target_id": target_id,
        "reason_code": reason_code,
        "metadata": values,
    }


__all__ = ["safe_audit"]
