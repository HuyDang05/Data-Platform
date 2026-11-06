from datetime import UTC, datetime, timedelta

import pytest

from data_platform.layer2.semantic_enrichment.domain.artifacts import (
    ArtifactKind,
    SemanticArtifact,
    reviewed_successor,
)
from data_platform.layer2.semantic_enrichment.domain.assessments import DerivedAssessment
from data_platform.layer2.semantic_enrichment.domain.conditions import (
    Condition,
    ConditionOperator,
    TruthValue,
    tri_and,
    tri_not,
    tri_or,
)
from data_platform.layer2.semantic_enrichment.domain.confidence import (
    CalibrationState,
    Confidence,
    Disposition,
    decide,
)
from data_platform.layer2.semantic_enrichment.domain.conflicts import (
    ConflictRecord,
    ConflictState,
    resolve_conflict,
)
from data_platform.layer2.semantic_enrichment.domain.identifiers import (
    SemanticIdentity,
    SessionIdentity,
    WorkIdentity,
)
from data_platform.layer2.semantic_enrichment.domain.invocations import (
    Invocation,
    InvocationBudget,
    InvocationState,
    mark_uncertain,
)
from data_platform.layer2.semantic_enrichment.domain.sessions import (
    SemanticSession,
    SessionState,
    WorkState,
    WorkUnit,
    advance_work,
    seal,
    start,
)
from data_platform.layer2.semantic_enrichment.domain.subjects import (
    ExactSubject,
    SemanticValue,
    SubjectKind,
    ValueState,
)
from data_platform.layer2.semantic_enrichment.domain.temporal import (
    TimeInterval,
    elapsed_calendar_days,
)

SHA = "a" * 64
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def _atom(value: TruthValue = TruthValue.TRUE) -> Condition:
    return Condition(ConditionOperator.ATOM, value, expression_code="fact")


def test_three_valued_truth_tables_and_condition_guards() -> None:
    assert tri_not(TruthValue.TRUE) == TruthValue.FALSE
    assert tri_not(TruthValue.FALSE) == TruthValue.TRUE
    assert tri_not(TruthValue.UNKNOWN) == TruthValue.UNKNOWN
    assert tri_and((TruthValue.FALSE, TruthValue.UNKNOWN)) == TruthValue.FALSE
    assert tri_and((TruthValue.TRUE, TruthValue.UNKNOWN)) == TruthValue.UNKNOWN
    assert tri_and((TruthValue.TRUE,)) == TruthValue.TRUE
    assert tri_or((TruthValue.TRUE, TruthValue.UNKNOWN)) == TruthValue.TRUE
    assert tri_or((TruthValue.FALSE, TruthValue.UNKNOWN)) == TruthValue.UNKNOWN
    assert tri_or((TruthValue.FALSE,)) == TruthValue.FALSE
    assert (
        Condition(ConditionOperator.NOT, TruthValue.UNKNOWN, children=(_atom(),)).evaluate()
        == TruthValue.FALSE
    )
    assert (
        Condition(
            ConditionOperator.OR, TruthValue.UNKNOWN, children=(_atom(TruthValue.FALSE), _atom())
        ).evaluate()
        == TruthValue.TRUE
    )
    with pytest.raises(ValueError, match="ATOM"):
        Condition(ConditionOperator.ATOM, TruthValue.TRUE)
    with pytest.raises(ValueError, match="NOT"):
        Condition(ConditionOperator.NOT, TruthValue.TRUE, children=())
    with pytest.raises(ValueError, match="AND/OR"):
        Condition(ConditionOperator.AND, TruthValue.TRUE, children=(_atom(),))


def test_identity_assessment_conflict_and_invocation_guards() -> None:
    for factory in (
        lambda: SemanticIdentity("", "logical", "artifact", 1),
        lambda: SemanticIdentity("org", "logical", "artifact", 0),
        lambda: SemanticIdentity("org", "logical", "artifact", 2),
        lambda: SemanticIdentity("org", "logical", "artifact", 2, "artifact"),
        lambda: SessionIdentity("org", "run", "step", -1),
        lambda: WorkIdentity(SessionIdentity("org", "run", "step", 0), "work", "bad"),
    ):
        with pytest.raises(ValueError):
            factory()
    with pytest.raises(ValueError, match="facts"):
        DerivedAssessment("", (), (), _atom(), "CODE")
    with pytest.raises(ValueError, match="conclusion"):
        DerivedAssessment("a", ("f",), ("p",), _atom(), "")
    with pytest.raises(ValueError, match="advisory"):
        DerivedAssessment("a", ("f",), ("p",), _atom(), "C", advisory=False)
    with pytest.raises(ValueError, match="two"):
        ConflictRecord("c", "key", ("one",))
    with pytest.raises(ValueError, match="resolution"):
        ConflictRecord("c", "key", ("a", "b"), resolution_id="winner")
    conflict = ConflictRecord("c", "key", ("a", "b"))
    assert (
        resolve_conflict(conflict, "winner", by_review=False).state
        == ConflictState.RESOLVED_BY_POLICY
    )
    reviewed = resolve_conflict(conflict, "winner", by_review=True)
    assert reviewed.state == ConflictState.RESOLVED_BY_REVIEW
    with pytest.raises(ValueError, match="only open"):
        resolve_conflict(reviewed, "again", by_review=True)
    invocation = Invocation("i", SHA, 0, InvocationState.RUNNING, 1, InvocationBudget())
    assert mark_uncertain(invocation).state == InvocationState.UNCERTAIN
    with pytest.raises(Exception, match="INVALID_TRANSITION"):
        mark_uncertain(mark_uncertain(invocation))
    with pytest.raises(ValueError, match="attempt"):
        Invocation("i", SHA, 0, InvocationState.RUNNING, 4, InvocationBudget())


def test_temporal_session_and_artifact_edge_paths() -> None:
    with pytest.raises(ValueError, match="timezone"):
        TimeInterval(datetime(2026, 1, 1))
    with pytest.raises(ValueError, match="reversed"):
        TimeInterval(NOW, NOW - timedelta(days=1))
    interval = TimeInterval(NOW, NOW + timedelta(days=1))
    with pytest.raises(ValueError, match="timezone"):
        interval.contains(datetime(2026, 1, 1))
    assert interval.overlaps(TimeInterval(NOW + timedelta(hours=2)))
    assert elapsed_calendar_days(NOW, NOW + timedelta(days=2)) == 2
    with pytest.raises(ValueError, match="reversed"):
        elapsed_calendar_days(NOW, NOW - timedelta(days=1))

    identity = SessionIdentity("org", "run", "step", 0)
    session = SemanticSession(identity, SHA, SHA, SHA, SHA, None, 1)
    running = start(session, fence_token=1)
    assert start(running, fence_token=1) is running
    with pytest.raises(Exception, match="INVALID_TRANSITION"):
        start(
            SemanticSession(identity, SHA, SHA, SHA, SHA, None, 1, SessionState.FAILED),
            fence_token=1,
        )
    work = WorkUnit(WorkIdentity(identity, "work", SHA))
    with pytest.raises(Exception, match="STALE_FENCE"):
        advance_work(work, WorkState.RUNNING, fence_token=2)
    with pytest.raises(Exception, match="INVALID_TRANSITION"):
        advance_work(work, WorkState.COMMITTED, fence_token=1)
    with pytest.raises(ValueError, match="terminal"):
        seal(running, (work,), batch_root=SHA, fence_token=1)
    with pytest.raises(Exception, match="STALE_FENCE"):
        seal(running, (work,), batch_root=SHA, fence_token=2)

    confidence = Confidence(10000, 10000, 10000, 10000, CalibrationState.CALIBRATED)
    subject = ExactSubject("org", SubjectKind.RECORD, "record", 1, SHA)
    artifact = SemanticArtifact(
        SemanticIdentity("org", "logical", "artifact-1", 1),
        subject,
        ArtifactKind.ENRICHMENT_VALUE,
        "customer.email",
        SemanticValue(ValueState.VALID, "protected", SHA),
        ("evidence",),
        SHA,
        10000,
        confidence,
        Disposition.ACCEPTED,
        SHA,
        confidence.decision_score_bp,
    )
    successor = reviewed_successor(
        artifact,
        artifact_id="artifact-2",
        artifact_checksum="b" * 64,
        receipt_id="receipt",
        disposition=Disposition.REJECTED,
    )
    assert successor.identity.predecessor_id == "artifact-1"
    with pytest.raises(ValueError, match="receipt"):
        reviewed_successor(
            artifact,
            artifact_id="artifact-2",
            artifact_checksum="b" * 64,
            receipt_id="",
            disposition=Disposition.REJECTED,
        )
    assert decide(confidence, support_coverage_bp=10000, hard_failure=True) == Disposition.REJECTED
