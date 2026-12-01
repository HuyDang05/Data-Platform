"""Compatibility registry for L2-M04 DRAFT contracts."""

SUPPORTED_CONTRACTS: dict[str, tuple[str, ...]] = {
    "normalization-policy": ("1.0",),
    "mapping-policy": ("1.0",),
    "normalized-field": ("1.0",),
    "normalized-record": ("1.0",),
    "normalized-artifact": ("1.0",),
    "transformation-event": ("1.0",),
    "transformation-lineage": ("1.0",),
    "validation-observation": ("1.0",),
    "normalization-checkpoint": ("1.0",),
    "normalization-batch": ("1.0",),
}


def supports(name: str, version: str) -> bool:
    return version in SUPPORTED_CONTRACTS.get(name, ())


__all__ = ["SUPPORTED_CONTRACTS", "supports"]
