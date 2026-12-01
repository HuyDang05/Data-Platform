from data_platform.layer4_access.m04_semantic_retriever.composition import build_semantic_retriever
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from tests.layer4_access.support.semantic_retriever_support import (
    CaptureTelemetry,
    FakePreparation,
    FakeSearch,
    make_request,
)


def test_query_vector_snippet_and_secret_canaries_are_absent_from_result_and_telemetry() -> None:
    value = make_request().model_dump(mode="json")
    canaries = ("QUERY-CANARY", "PII-CANARY", "SECRET-CANARY", "DENIED-ID-CANARY")
    value["query"]["text"] = " ".join(canaries)
    request = type(make_request()).model_validate(value)
    telemetry = CaptureTelemetry()
    result = build_semantic_retriever(
        {Modality.LEXICAL: FakePreparation()},
        FakeSearch(),
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        lexical_preparation_accepted=True,
        l3_m02_contract_accepted=True,
        l3_m04_binding_accepted=True,
        telemetry=telemetry,
    ).retrieve(request)
    exposed = result.model_dump_json() + repr(telemetry.events)
    assert not any(item in exposed for item in canaries)
    assert "values" not in result.model_dump(mode="json")
