"""Evidence-bound identifier normalization adapters."""

import idna


def normalize_email(value: str) -> str:
    if value.count("@") != 1:
        raise ValueError("INVALID_EMAIL_SYNTAX")
    local, domain = value.rsplit("@", 1)
    if not local or not domain:
        raise ValueError("INVALID_EMAIL_SYNTAX")
    return f"{local}@{idna.encode(domain, uts46=False).decode('ascii').lower()}"


def normalize_phone(value: str, *, region: str | None = None) -> str:
    try:
        import phonenumbers
    except ImportError as exc:  # pragma: no cover - installation gate
        raise RuntimeError("PHONE_METADATA_UNAVAILABLE") from exc
    if not value.startswith("+") and not region:
        raise ValueError("PHONE_REGION_MISSING")
    try:
        parsed = phonenumbers.parse(value, region)
    except phonenumbers.NumberParseException as exc:
        raise ValueError("INVALID_PHONE") from exc
    if not phonenumbers.is_possible_number(parsed) or not phonenumbers.is_valid_number(parsed):
        raise ValueError("INVALID_PHONE")
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def normalize_customer_code(value: str, *, strip_edges: bool = False) -> str:
    normalized = value.strip() if strip_edges else value
    if not normalized:
        raise ValueError("INVALID_CUSTOMER_CODE")
    return normalized


__all__ = ["normalize_customer_code", "normalize_email", "normalize_phone"]
