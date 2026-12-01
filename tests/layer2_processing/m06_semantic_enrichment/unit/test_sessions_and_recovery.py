import pytest

from data_platform.layer2_processing.m06_semantic_enrichment.domain.errors import (
    SemanticDomainError,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.identifiers import (
    SessionIdentity,
    WorkIdentity,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.sessions import (
    SemanticSession,
    WorkState,
    WorkUnit,
    advance_work,
    seal,
    start,
)

SHA = "a" * 64


def _session() -> SemanticSession:
    return SemanticSession(
        SessionIdentity("org-1", "run-1", "step-1", 0),
        SHA,
        SHA,
        SHA,
        SHA,
        None,
        1,
    )


def test_stale_fence_cannot_mutate_session() -> None:
    with pytest.raises(SemanticDomainError, match="STALE_FENCE"):
        start(_session(), fence_token=2)


def test_session_seals_only_terminal_exact_work() -> None:
    session = start(_session(), fence_token=1)
    work = WorkUnit(WorkIdentity(session.identity, "work-1", SHA))
    work = advance_work(work, WorkState.RUNNING, fence_token=1)
    work = advance_work(work, WorkState.VALIDATED, fence_token=1)
    work = advance_work(work, WorkState.COMMITTED, fence_token=1, output_root=SHA)
    sealed = seal(session, (work,), batch_root=SHA, fence_token=1)
    assert sealed.state == "SEALED"
    assert seal(sealed, (work,), batch_root=SHA, fence_token=1) is sealed
