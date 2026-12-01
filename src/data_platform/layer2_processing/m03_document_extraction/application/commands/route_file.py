"""Deterministic MIME plus validated-signature parser routing."""

from data_platform.layer2_processing.m03_document_extraction.application.models import (
    RouteDecision,
    VerifiedFile,
)
from data_platform.layer2_processing.m03_document_extraction.domain import ExtractionPolicy, route
from data_platform.layer2_processing.m03_document_extraction.ports import (
    ExtractionContentStore,
    ParserRegistry,
)


class RouteFile:
    def __init__(self, content: ExtractionContentStore, parsers: ParserRegistry) -> None:
        self._content = content
        self._parsers = parsers

    def __call__(
        self, organization_id: str, verified: VerifiedFile, policy: ExtractionPolicy
    ) -> RouteDecision:
        prefix = self._content.read_range(organization_id, verified.content_key, 0, 8192)
        format_name = route(verified.handle.descriptor.snapshot.mime_type, prefix)
        parser = self._parsers.resolve(format_name)
        return RouteDecision(
            format=format_name,
            parser_name=parser.name,
            parser_version=parser.version,
            parser_policy_digest=policy.checksum,
        )


__all__ = ["RouteFile"]
