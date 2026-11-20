"""Payload-free domain errors for L3-M04."""


class MetadataLineageError(ValueError):
    code = "L3-M04-DOMAIN-ERROR"

    def __init__(self, safe_message: str | None = None) -> None:
        super().__init__(safe_message or self.code)


class IntegrityError(MetadataLineageError):
    code = "L3-M04-INTEGRITY"


class AuthorizationError(MetadataLineageError):
    code = "L3-M04-DENIED"


class StaleFenceError(MetadataLineageError):
    code = "L3-M04-STALE-FENCE"


class MissingLineageError(MetadataLineageError):
    code = "L3-M04-REQUIRED-LINEAGE-MISSING"


class RebuildNotPossibleError(MetadataLineageError):
    code = "L3-M04-REBUILD-NOT-POSSIBLE"


__all__ = [
    "AuthorizationError",
    "IntegrityError",
    "MetadataLineageError",
    "MissingLineageError",
    "RebuildNotPossibleError",
    "StaleFenceError",
]
