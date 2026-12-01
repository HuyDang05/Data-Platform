from contextlib import AbstractContextManager
from types import SimpleNamespace
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ImmutableArtifactReferenceV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.application.queries import (
    resolve_normalization_batch_reference as resolver_module,
)


def _artifact(number: int, checksum: str, kind: str = "NORMALIZATION_BATCH") -> Any:
    return ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=number),
        artifact_kind=kind,
        artifact_version=1,
        checksum_sha256=checksum * 64,
    )


def test_resolve_many_reads_once_and_omits_anything_that_does_not_match() -> None:
    calls: list[tuple[UUID, ...]] = []

    class Store:
        def get_batches(self, org: str, batch_ids: tuple[UUID, ...]) -> dict[UUID, Any]:
            calls.append(batch_ids)
            return {
                UUID(int=1): SimpleNamespace(root_checksum="a" * 64, output_count=3),
                UUID(int=2): SimpleNamespace(root_checksum="f" * 64, output_count=4),
            }

    class Uow(AbstractContextManager[Any]):
        store = Store()

        def __exit__(self, *args: object) -> None:
            return None

    resolver = resolver_module.ResolveNormalizationBatchReference(Uow)  # type: ignore[arg-type]
    found = resolver.resolve_many(
        "org-a",
        [
            _artifact(1, "a"),
            _artifact(2, "b"),  # checksum differs from the sealed batch
            _artifact(3, "c"),  # no batch
            _artifact(4, "d", kind="RAW_ENVELOPE_BATCH"),
        ],
    )

    assert list(found) == [UUID(int=1)]
    assert calls == [(UUID(int=1), UUID(int=2), UUID(int=3))]
    assert resolver.resolve_many("org-a", [_artifact(4, "d", kind="RAW_ENVELOPE_BATCH")]) == {}
    assert len(calls) == 1
