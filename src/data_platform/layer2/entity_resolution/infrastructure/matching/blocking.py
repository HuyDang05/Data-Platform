import hashlib
from collections.abc import Mapping


def keyed_block_digest(organization_key: bytes, code: str, normalized_value: str) -> str:
    return hashlib.blake2b(
        f"{code}\0{normalized_value}".encode(), key=organization_key, digest_size=32
    ).hexdigest()


def derive_blocks(
    values: Mapping[str, str], organization_key: bytes
) -> tuple[tuple[str, str], ...]:
    codes = {
        "customer_id": "EXACT_IDENTIFIER",
        "email": "NORMALIZED_EMAIL",
        "phone": "NORMALIZED_PHONE",
        "order_number": "ORDER_NUMBER",
        "ticket_number": "TICKET_NUMBER",
        "foreign_reference": "FOREIGN_REFERENCE",
        "mention_key": "MENTION_KEY",
    }
    return tuple(
        (codes[field], keyed_block_digest(organization_key, codes[field], value))
        for field, value in sorted(values.items())
        if field in codes and value
    )
