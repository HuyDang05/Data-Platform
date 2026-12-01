from datetime import UTC, datetime

import pytest

from data_platform.layer3_storage.m01_curated_store.domain.artifacts import (
    ArtifactState,
    CuratedArtifactVersion,
)
from data_platform.layer3_storage.m01_curated_store.domain.errors import IntegrityConflict
from data_platform.layer3_storage.m01_curated_store.domain.integrity import (
    PageIdentity,
    PageReceipt,
    canonical_root,
    resolve_replay,
)

SHA = "c" * 64


def _receipt(checksum: str = SHA) -> PageReceipt:
    return PageReceipt(
        PageIdentity("org-1", "manifest-1", 1, "NORMALIZED_RECORDS", "artifact-1", 1, "page-1"),
        checksum,
        1,
        canonical_root([{"row_key": "customer-1", "checksum": SHA}]),
        1,
        0,
        "validation-1",
        SHA,
        "d" * 64,
        datetime.now(UTC),
        "corr-1",
    )


@pytest.mark.unit
def test_canonical_root_is_ordered_and_deterministic() -> None:
    first = canonical_root([{"b": 2, "a": 1}])
    assert first == canonical_root([{"a": 1, "b": 2}])
    assert first != canonical_root([{"a": 1, "b": 3}])


@pytest.mark.unit
def test_exact_replay_returns_prior_receipt_and_conflict_never_overwrites() -> None:
    prior = _receipt()
    assert resolve_replay(prior, _receipt()) is prior
    with pytest.raises(IntegrityConflict):
        resolve_replay(prior, _receipt("e" * 64))
    assert prior.page_checksum == SHA


@pytest.mark.unit
def test_artifact_terminal_states_cannot_be_rewritten() -> None:
    artifact = CuratedArtifactVersion(
        "org-1",
        "artifact-1",
        1,
        SHA,
        "NORMALIZED_RECORDS",
        "L2-M04",
        1,
        SHA,
    )
    verified = artifact.verify(1, SHA)
    assert verified.state is ArtifactState.VERIFIED
    with pytest.raises(ValueError):
        verified.fail_integrity()
