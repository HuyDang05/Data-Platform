from datetime import datetime, timedelta
from uuid import UUID

import pytest

from data_platform.layer1.validation_discovery.domain.errors import ReferenceUnavailable
from data_platform.layer1.validation_discovery.domain.manifests import (
    INLINE_LIMIT,
    CandidateState,
    ManifestCandidate,
    SourceManifest,
    StructureLocation,
)
from data_platform.layer1.validation_discovery.domain.references import issue_reference
from data_platform.layer1.validation_discovery.domain.values import ChangeType
from data_platform.layer1.validation_discovery.infrastructure.db.mappers import (
    candidate_to_row,
    row_to_candidate,
)


@pytest.mark.unit
def test_inline_boundary_and_reference_lifecycle(now: datetime) -> None:
    assert StructureLocation(INLINE_LIMIT, "a" * 64, inline=b"x")
    with pytest.raises(ValueError):
        StructureLocation(INLINE_LIMIT + 1, "a" * 64, inline=b"x")
    reference = issue_reference(
        reference_id=UUID(int=1),
        source_id=UUID(int=2),
        config_version_id=UUID(int=3),
        manifest_id=UUID(int=4),
        capabilities={"READ"},
        allowed_capabilities={"READ", "LIST"},
        now=now,
    )
    assert reference.expires_at == now + timedelta(hours=24)
    assert reference.resolve(now=now, requested={"READ"}) == reference
    with pytest.raises(ReferenceUnavailable):
        reference.revoke("test").resolve(now=now, requested={"READ"})
    assert reference.expire(now + timedelta(hours=25)).state.value == "EXPIRED"
    with pytest.raises(ValueError):
        issue_reference(
            reference_id=UUID(int=5),
            source_id=UUID(int=2),
            config_version_id=UUID(int=3),
            manifest_id=UUID(int=4),
            capabilities={"WRITE"},
            allowed_capabilities={"READ"},
            now=now,
        )
    candidate = ManifestCandidate(
        UUID(int=6),
        UUID(int=2),
        UUID(int=3),
        UUID(int=7),
        StructureLocation(1, "a" * 64, inline=b"x"),
        "a" * 64,
        ChangeType.INITIAL,
        now,
    )
    assert candidate.publish().state is CandidateState.PUBLISHED
    manifest = SourceManifest(UUID(int=8), UUID(int=2), 1, candidate.candidate_id, "a" * 64, now)
    assert not manifest.supersede(now).current


def test_candidate_binding_provenance_survives_database_row_round_trip(now: datetime) -> None:
    candidate = ManifestCandidate(
        UUID(int=21),
        UUID(int=22),
        UUID(int=23),
        UUID(int=24),
        StructureLocation(4, "b" * 64, inline=b"[{}]"),
        "b" * 64,
        ChangeType.NO_CHANGE,
        now,
        provenance={
            "source_id": str(UUID(int=22)),
            "config_version_id": str(UUID(int=23)),
            "discovery_run_id": str(UUID(int=24)),
            "connector_key": "google-drive",
        },
        policy_version="asset-eligibility-v1",
    )

    restored = row_to_candidate(candidate_to_row(candidate, "thesis-org"))

    assert restored == candidate
    assert restored.structure.inline == b"[{}]"
