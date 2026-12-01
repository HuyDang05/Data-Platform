"""Run and validate one bounded parser unit."""

from data_platform.layer2_processing.m03_document_extraction.application.models import (
    UnitCommit,
    UnitWork,
)
from data_platform.layer2_processing.m03_document_extraction.domain import (
    ParserUnitReceipt,
    canonical_json,
)
from data_platform.layer2_processing.m03_document_extraction.ports import (
    BoundedParserRunner,
    ParserRegistry,
)


class ExtractNextUnit:
    def __init__(self, parsers: ParserRegistry, runner: BoundedParserRunner) -> None:
        self._parsers = parsers
        self._runner = runner

    def __call__(self, work: UnitWork) -> UnitCommit:
        parser = self._parsers.resolve(work.parser_input.format)
        result = self._runner.run(parser, work.parser_input)
        if result.unit_id != work.parser_input.unit_id:
            raise ValueError("L2-M03-BINDING-MISMATCH")
        if len(result.elements) > work.parser_input.max_elements:
            raise ValueError("L2-M03-LIMIT-EXCEEDED")
        encoded = canonical_json(result.elements)
        if len(encoded) > work.parser_input.max_bytes or len(encoded) != result.canonical_bytes:
            raise ValueError("L2-M03-LIMIT-EXCEEDED")
        import hashlib

        _ = ParserUnitReceipt(
            unit_id=result.unit_id,
            sequence=work.checkpoint.sequence,
            first_reading_order=result.elements[0].reading_order,
            last_reading_order=result.elements[-1].reading_order,
            element_count=len(result.elements),
            checksum=hashlib.sha256(encoded).hexdigest(),
        )
        return UnitCommit(
            elements=result.elements,
            checkpoint=work.checkpoint,
            duplicate=False,
            next_position=result.next_position,
            complete=result.complete,
            next_secondary=result.next_secondary,
        )


__all__ = ["ExtractNextUnit"]
