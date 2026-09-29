"""Artifact write transient failure, checksum mismatch, and orphan reconcile."""

from __future__ import annotations

import pytest

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.run_states import StepRunStatus
from data_platform.layer2.infrastructure.staging.memory import MemoryArtifactStaging
from data_platform.layer2.infrastructure.staging.s3 import S3ArtifactStaging
from unit.layer2.conftest_f008 import TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store


class _FakeS3:
    def __init__(self) -> None:
        self.puts: list[dict[str, object]] = []
        self.deletes: list[dict[str, object]] = []

    def put_object(self, **kwargs: object) -> None:
        self.puts.append(dict(kwargs))

    def delete_object(self, **kwargs: object) -> None:
        self.deletes.append(dict(kwargs))


@pytest.mark.integration
def test_artifact_write_transient_retries_without_duplicate_manifest() -> None:
    store = queued_intake_store()
    access = gold_access()
    run_id = next(iter(store.runs))
    staging = MemoryArtifactStaging(remaining_failures=1)
    with pytest.raises(Layer2Error) as caught:
        process_structured(store, access, staging=staging).execute(TENANT, run_id)
    assert caught.value.code == Layer2ErrorCode.L2_ARTIFACT_WRITE_FAILED.value
    assert store.extracted_batches == []
    assert staging.write_calls == 1

    result = process_structured(store, access, staging=staging).execute(TENANT, run_id)
    assert result.batch_count == 4
    assert result.step_status == StepRunStatus.SUCCEEDED_WITH_WARNINGS.value
    assert [int(row["batch_sequence"]) for row in store.extracted_batches] == [1, 2, 3, 4]
    assert len(store.artifacts) == 8
    assert staging.write_calls == 9


@pytest.mark.integration
def test_checksum_mismatch_does_not_commit_batch() -> None:
    store = queued_intake_store()
    access = gold_access()
    staging = MemoryArtifactStaging(checksum_mismatch=True)
    with pytest.raises(Layer2Error) as caught:
        process_structured(store, access, staging=staging).execute(TENANT, next(iter(store.runs)))
    assert caught.value.code == Layer2ErrorCode.L2_ARTIFACT_CHECKSUM_MISMATCH.value
    assert store.extracted_batches == []
    assert store.artifacts == []


@pytest.mark.integration
def test_orphan_artifact_is_reconciled_before_rewrite() -> None:
    store = queued_intake_store()
    access = gold_access()
    run_id = next(iter(store.runs))
    staging = MemoryArtifactStaging()
    with pytest.raises(Layer2Error):
        process_structured(store, access, staging=staging, halt_before_commit_sequence=3).execute(
            TENANT, run_id
        )
    assert [int(row["batch_sequence"]) for row in store.extracted_batches] == [1, 2]
    assert staging.uncommitted(run_id)

    result = process_structured(store, access, staging=staging).execute(TENANT, run_id)
    assert result.batch_count == 4
    assert staging.orphan_ids
    assert not staging.uncommitted(run_id)
    assert [int(row["batch_sequence"]) for row in store.extracted_batches] == [1, 2, 3, 4]


@pytest.mark.integration
def test_s3_staging_put_and_orphan_delete() -> None:
    client = _FakeS3()
    staging = S3ArtifactStaging(client=client, bucket="layer2-structured")
    from uuid import uuid4

    written = staging.write(
        tenant_id="local-demo",
        run_id=uuid4(),
        kind="EXTRACTED_BATCH",
        payload=b'{"id":1}',
        content_type="application/x-ndjson",
        step_id=uuid4(),
        sequence=1,
        attempt_number=1,
    )
    assert client.puts
    assert str(written["uri"]).startswith("s3://layer2-structured/")
    staging.mark_orphan(
        tenant_id="local-demo",
        run_id=written["run_id"],  # type: ignore[arg-type]
        artifact_id=written["artifact_id"],  # type: ignore[arg-type]
    )
    assert client.deletes
