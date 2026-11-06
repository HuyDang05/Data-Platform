from datetime import UTC, datetime, timedelta

from data_platform.layer2.semantic_enrichment.domain.conflicts import (
    ConflictRecord,
    FieldCandidate,
    choose_candidate,
)
from data_platform.layer2.semantic_enrichment.domain.subjects import SemanticValue, ValueState
from data_platform.layer2.semantic_enrichment.domain.temporal import TimeInterval

SHA_A = "a" * 64
SHA_B = "b" * 64
NOW = datetime(2026, 11, 5, tzinfo=UTC)


def _candidate(
    identity: str,
    checksum: str,
    *,
    rank: int,
    verified: bool,
    start: datetime,
    end: datetime | None = None,
) -> FieldCandidate:
    return FieldCandidate(
        candidate_id=identity,
        semantic_key="customer.tier",
        value=SemanticValue(ValueState.VALID, f"encrypted://{identity}", checksum),
        source_rank=rank,
        effective=TimeInterval(start, end),
        verified=verified,
        evidence_ids=(checksum,),
    )


def test_t06_01_verified_effective_source_wins() -> None:
    winner = _candidate("verified", SHA_A, rank=1, verified=True, start=NOW - timedelta(days=1))
    expired = _candidate(
        "crm",
        SHA_B,
        rank=10,
        verified=False,
        start=NOW - timedelta(days=10),
        end=NOW - timedelta(days=2),
    )
    assert choose_candidate((expired, winner), NOW) == winner


def test_t06_02_equal_rank_conflict_remains_open() -> None:
    left = _candidate("left", SHA_A, rank=5, verified=True, start=NOW)
    right = _candidate("right", SHA_B, rank=5, verified=True, start=NOW)
    result = choose_candidate((left, right), NOW)
    assert isinstance(result, ConflictRecord)
    assert result.state == "OPEN"
    assert result.resolution_id is None


def test_t06_03_missing_never_becomes_a_value() -> None:
    missing = FieldCandidate(
        candidate_id="missing",
        semantic_key="customer.email",
        value=SemanticValue(ValueState.MISSING),
        source_rank=100,
        effective=TimeInterval(NOW),
        verified=True,
        evidence_ids=(SHA_A,),
    )
    assert choose_candidate((missing,), NOW) is None
