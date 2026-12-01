from dataclasses import dataclass

from data_platform.layer4_access.m04_semantic_retriever.application.ports import (
    Cancellation,
    Clock,
    QueryPreparationPort,
)
from data_platform.layer4_access.m04_semantic_retriever.composition import (
    SemanticRetrieverFacade,
    build_semantic_retriever,
)
from data_platform.layer4_access.m04_semantic_retriever.domain.errors import (
    DependencyError,
    ReasonCode,
    Retryability,
)
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from tests.layer4_access.support.semantic_retriever_support import (
    FakeCancellation,
    FakeClock,
    FakePreparation,
    FakeSearch,
    make_request,
)


def _facade(
    preparation: QueryPreparationPort,
    *,
    clock: Clock | None = None,
    cancellation: Cancellation | None = None,
) -> SemanticRetrieverFacade:
    return build_semantic_retriever(
        {Modality.LEXICAL: preparation},
        FakeSearch(),
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        lexical_preparation_accepted=True,
        l3_m02_contract_accepted=True,
        l3_m04_binding_accepted=True,
        clock=clock or FakeClock(),
        cancellation=cancellation or FakeCancellation(),
    )


def test_cancelled_request_performs_no_preparation_or_search() -> None:
    preparation = FakePreparation()
    result = _facade(preparation, cancellation=FakeCancellation(True)).retrieve(make_request())
    assert result.status == "CANCELLED"
    assert result.search_call_count == 0
    assert not preparation.calls


@dataclass(slots=True)
class AdvancingClock:
    value: int = -2

    def now_ms(self) -> int:
        self.value += 2
        return self.value


def test_expired_original_deadline_stops_before_preparation() -> None:
    preparation = FakePreparation()
    result = _facade(preparation, clock=AdvancingClock()).retrieve(make_request(deadline_ms=1))
    assert result.status == "DEADLINE_EXCEEDED"
    assert not preparation.calls


def test_retryable_preparation_failure_is_bounded() -> None:
    preparation = FakePreparation(
        fail=DependencyError(
            ReasonCode.DEPENDENCY_FAILURE,
            "temporary preparation failure",
            Retryability.WITHIN_DEADLINE,
        )
    )
    result = _facade(preparation).retrieve(make_request(retries=1))
    assert result.status == "FAILED"
    assert len(preparation.calls) == 2
    assert result.search_call_count == 0
