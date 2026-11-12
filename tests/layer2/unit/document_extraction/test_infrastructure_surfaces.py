import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest

from data_platform.layer2.document_extraction.application import MaterializeFile, RouteFile
from data_platform.layer2.document_extraction.application.status import failure_status
from data_platform.layer2.document_extraction.composition import (
    DocumentExtractionGate,
    build_document_extraction_composition,
)
from data_platform.layer2.document_extraction.domain import ExtractionPolicy
from data_platform.layer2.document_extraction.domain.errors import BindingMismatch
from data_platform.layer2.document_extraction.infrastructure.content import (
    LocalExtractionContentStore,
)
from data_platform.layer2.document_extraction.infrastructure.db import (
    SealedDocumentProjection,
    SqlExtractionUnitOfWork,
)
from data_platform.layer2.document_extraction.infrastructure.db.repositories import (
    SqlExtractionStore,
)
from data_platform.layer2.document_extraction.infrastructure.layer1_reader import (
    Layer1FileReaderAdapter,
)
from data_platform.layer2.document_extraction.infrastructure.messaging.serialization import (
    deserialize_command,
    serialize_status,
)
from data_platform.layer2.document_extraction.ports import CommandReceipt
from data_platform.layer2.document_extraction.public.v1 import (
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionPageV1,
)
from data_platform.layer2.processing_workflow.public.v1.common import CorrelationV1
from tests.layer2.unit.document_extraction.test_materialize_file import Reader, _request


class Parser:
    name = "m03-strict-utf8"
    version = "1.0.0"

    def parse_unit(self, value: object) -> object:
        return value


class Registry:
    parser = Parser()

    def resolve(self, format_name: str) -> Parser:
        if format_name != "TXT":
            raise ValueError("unsupported")
        return self.parser


@pytest.mark.unit
def test_sql_store_accepts_slotted_command_receipt() -> None:
    session = Mock()
    store = SqlExtractionStore(session)
    receipt = CommandReceipt(
        organization_id="acme",
        command_id=uuid4(),
        command_digest="a" * 64,
        semantic_effect_key="b" * 64,
        session_id=uuid4(),
        delivery_count=1,
        accepted_at=datetime.now(UTC),
    )

    store.add_command(receipt)

    row = session.add.call_args.args[0]
    assert row.command_id == receipt.command_id
    assert row.semantic_effect_key == receipt.semantic_effect_key


@pytest.mark.unit
def test_route_projection_serialization_and_layer1_adapter(tmp_path: Path) -> None:
    request = _request()
    body = b"plain text"
    reader = Reader(request, body)
    content = LocalExtractionContentStore(tmp_path)
    verified = MaterializeFile(reader, content)(request, ExtractionPolicy(range_bytes=4))
    decision = RouteFile(content, Registry())("acme", verified, ExtractionPolicy())  # type: ignore[arg-type]
    assert decision.format == "TXT"
    adapter = Layer1FileReaderAdapter(reader)
    assert adapter.open_file_v2(request) == reader.handle

    command_path = Path(
        "specs/006-l2-m01-processing-orchestrator/contracts/examples/processing-step-command-m03-v1.json"
    )
    command = deserialize_command(command_path.read_bytes())
    assert command.target_module == "L2-M03"
    status = failure_status(
        status_id=uuid4(),
        command_id=command.command_id,
        organization_id="acme-data",
        run_id=command.context.run_id,
        step_run_id=command.context.step_run_id,
        attempt=1,
        fencing_token=1,
        error=BindingMismatch(),
        occurred_at=datetime.now(UTC),
        correlation=CorrelationV1(correlation_id=uuid4(), causation_id=uuid4()),
    )
    assert b"document_body" not in serialize_status(status)

    examples = Path("specs/008-l2-m03-document-content-extraction/contracts/examples")
    page = DocumentExtractionPageV1.model_validate(
        json.loads((examples / "document-extraction-page-v1.json").read_text())
    )
    read_request = DocumentExtractionBatchReadRequestV1.model_validate(
        json.loads((examples / "document-extraction-batch-read-request-v1.json").read_text())
    )
    projection = SealedDocumentProjection(lambda _value: page)
    assert projection.read_sealed_page(read_request) == page
    assert (
        projection.read_sealed_page(read_request.model_copy(update={"artifact_checksum": "0" * 64}))
        is None
    )


@pytest.mark.unit
def test_composition_and_sql_uow_gates(tmp_path: Path) -> None:
    request = _request()
    reader = Reader(request, b"text")

    class StoreUow:
        store = object()

        def __enter__(self) -> "StoreUow":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def commit(self) -> None:
            return None

        def rollback(self) -> None:
            return None

    with pytest.raises(ValueError, match="file-reader"):
        build_document_extraction_composition(
            DocumentExtractionGate(True, False, True, True, "development"),
            reader=reader,
            parsers=Registry(),
            uow=lambda: StoreUow(),  # type: ignore[arg-type]
            local_content_root=tmp_path,
        )
    composition = build_document_extraction_composition(
        DocumentExtractionGate(True, True, True, True, "development"),
        reader=reader,
        parsers=Registry(),
        uow=lambda: StoreUow(),  # type: ignore[arg-type]
        local_content_root=tmp_path,
    )
    assert composition.runtime_mounted is True

    class Session:
        committed = rolled_back = closed = False

        def commit(self) -> None:
            self.committed = True

        def rollback(self) -> None:
            self.rolled_back = True

        def close(self) -> None:
            self.closed = True

    sql_session = Session()
    uow = SqlExtractionUnitOfWork(lambda: sql_session)  # type: ignore[arg-type]
    with uow:
        uow.commit()
        uow.rollback()
    assert sql_session.committed and sql_session.rolled_back and sql_session.closed


@pytest.mark.unit
def test_local_content_fail_closed_edges(tmp_path: Path) -> None:
    store = LocalExtractionContentStore(tmp_path)
    with pytest.raises(ValueError, match="KIND"):
        store.stage("acme", "CSV", "raw/key")
    with pytest.raises(ValueError, match="INVALID"):
        store.stage("acme", "RAW", "../escape")
    store.stage("acme", "RAW", "raw/key")
    with pytest.raises(ValueError, match="EMPTY"):
        store.append("acme", "raw/key", b"")
    with pytest.raises(ValueError, match="NOT-STAGED"):
        store.seal("acme", "raw/key")
    assert store.delete_orphan("acme", "raw/missing") is False
