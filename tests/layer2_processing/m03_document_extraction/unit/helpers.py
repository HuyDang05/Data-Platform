"""Shared parser test values."""

from data_platform.layer2_processing.m03_document_extraction.domain import ParserUnitInput


def unit(format_name: str) -> ParserUnitInput:
    return ParserUnitInput(
        unit_id="a" * 64,
        format=format_name,
        raw_file_reference="memory://fixture",
        raw_file_sha256="b" * 64,
        document_version_id="c" * 64,
        provider_version="1",
        reading_order_start=1,
        start_position=0,
        max_bytes=8 * 1024 * 1024,
        max_elements=500,
        timeout_seconds=30,
    )


__all__ = ["unit"]
