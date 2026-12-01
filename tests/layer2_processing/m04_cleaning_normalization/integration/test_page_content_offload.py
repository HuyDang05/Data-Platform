"""M04 batch pages live in content storage; the database row is a pointer."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import create_engine, insert, select, update
from sqlalchemy.orm import Session

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.content import (
    LocalNormalizationContentStore,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db import (
    SqlNormalizationStore,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.models import (
    BATCH_PAGES,
    BATCH_RECEIPTS,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.repositories import (
    _BATCH,
    _PAGE,
    PAGE_CONTENT_REFERENCE_PREFIX,
    _metadata,
    _payload,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    Completeness,
    FieldState,
    InputKind,
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceV1,
    NormalizationInputBindingV1,
    NormalizedFieldV1,
    NormalizedRecordV1,
    NormalizedValueV1,
    OutputKind,
    PolicyBindingV1,
    RawEvidenceReferenceV1,
    ValueKind,
)

BATCH_ID = UUID(int=8)
ROOT = "8" * 64


def _page() -> tuple[NormalizationBatchReferenceV1, NormalizationBatchPageV1]:
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=1),
        artifact_kind="RAW_ENVELOPE_BATCH",
        artifact_version=1,
        checksum_sha256="a" * 64,
    )
    binding = NormalizationInputBindingV1(
        organization_id="org",
        input_kind=InputKind.RAW_ENVELOPE_BATCH,
        artifact=artifact,
        source={
            "source_id": UUID(int=2),
            "config_version_id": UUID(int=3),
            "manifest_id": UUID(int=4),
            "manifest_version": 1,
            "reference_id": UUID(int=5),
            "asset_id": "asset",
        },
        upstream_batch_checksum="a" * 64,
        input_binding_digest="b" * 64,
    )
    policy = PolicyBindingV1(
        normalization_policy_id="norm",
        normalization_policy_version="1",
        normalization_policy_checksum="c" * 64,
        mapping_policy_id="map",
        mapping_policy_version="1",
        mapping_policy_checksum="d" * 64,
        binding_digest="e" * 64,
    )
    field = NormalizedFieldV1(
        field_id="1" * 64,
        canonical_path="customer.name",
        state=FieldState.VALID,
        value=NormalizedValueV1(kind=ValueKind.TEXT, value="Alice"),
        evidence=(
            RawEvidenceReferenceV1(
                upstream_artifact=artifact,
                source_identity="record",
                source_path="name",
                raw_value_checksum="f" * 64,
            ),
        ),
        mapping_rule_id="name",
        transformation_reason="UNICODE_NFC",
        field_checksum="2" * 64,
    )
    output = NormalizedRecordV1(
        organization_id="org",
        run_id=UUID(int=6),
        step_run_id=UUID(int=7),
        output_id="3" * 64,
        output_version=1,
        input_binding=binding,
        policy_binding=policy,
        completeness=Completeness.COMPLETE,
        fields=(field,),
        lineage_root="4" * 64,
        observation_root="5" * 64,
        created_at=datetime(2026, 10, 28, tzinfo=UTC),
        output_checksum="6" * 64,
        source_record_id="7" * 64,
    )
    reference = NormalizationBatchReferenceV1(
        organization_id="org",
        batch_id=BATCH_ID,
        output_kind=OutputKind.NORMALIZED_RECORD,
        output_count=1,
        root_checksum=ROOT,
        terminal_checkpoint_id=UUID(int=9),
    )
    page = NormalizationBatchPageV1(
        organization_id="org",
        batch_id=BATCH_ID,
        root_checksum=ROOT,
        outputs=(output,),
        page_checksum="9" * 64,
    )
    return reference, page


def _session(reference: NormalizationBatchReferenceV1) -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    connection = engine.connect()
    connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS layer2_processing")
    BATCH_RECEIPTS.create(connection)
    BATCH_PAGES.create(connection)
    session = Session(bind=connection)
    session.execute(
        insert(BATCH_RECEIPTS).values(
            **_metadata("org", str(BATCH_ID), _payload(_BATCH, reference), state="SEALED")
        )
    )
    return session


def _request() -> NormalizationBatchReadRequestV1:
    return NormalizationBatchReadRequestV1(
        organization_id="org",
        consumer_module="L2-M05",
        batch_id=BATCH_ID,
        root_checksum=ROOT,
    )


def test_page_outputs_are_stored_in_content_store_not_inline(tmp_path: Path) -> None:
    reference, page = _page()
    session = _session(reference)
    content = LocalNormalizationContentStore(tmp_path)
    store = SqlNormalizationStore(session, content)

    store.put_page(page)

    stored = session.execute(select(BATCH_PAGES.c.safe_payload)).scalar_one()
    assert stored.startswith(PAGE_CONTENT_REFERENCE_PREFIX)
    assert len(stored) < 200
    assert len(_payload(_PAGE, page)) > len(stored)
    assert store.read_page(_request()) == page


def test_legacy_inline_page_rows_remain_readable(tmp_path: Path) -> None:
    reference, page = _page()
    session = _session(reference)
    SqlNormalizationStore(session).put_page(page)

    reader = SqlNormalizationStore(session, LocalNormalizationContentStore(tmp_path))

    assert reader.read_page(_request()) == page


def test_tampered_page_content_is_rejected(tmp_path: Path) -> None:
    reference, page = _page()
    session = _session(reference)
    content = LocalNormalizationContentStore(tmp_path)
    store = SqlNormalizationStore(session, content)
    store.put_page(page)
    forged = page.model_copy(update={"page_checksum": "0" * 64})
    key, checksum, _ = content.stage("org", _payload(_PAGE, forged))
    forged_key = content.seal("org", key, checksum)
    session.execute(
        update(BATCH_PAGES).values(
            safe_payload=PAGE_CONTENT_REFERENCE_PREFIX
            + f'{{"content_key":"{forged_key}","sha256":"{checksum}"}}'.encode()
        )
    )

    with pytest.raises(ValueError, match="CHECKSUM-MISMATCH"):
        store.read_page(_request())


def test_pointer_rows_require_a_bound_content_store(tmp_path: Path) -> None:
    reference, page = _page()
    session = _session(reference)
    SqlNormalizationStore(session, LocalNormalizationContentStore(tmp_path)).put_page(page)

    with pytest.raises(ValueError, match="PAGE-CONTENT-STORE-UNAVAILABLE"):
        SqlNormalizationStore(session).read_page(_request())
