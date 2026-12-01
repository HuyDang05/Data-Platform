"""Model-assisted M06: frugal calls, rule/model adjudication, cache, quota and resilience."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

import httpx
import pytest

from data_platform.layer2_processing.m06_semantic_enrichment.application.model_assist import (
    AssistLimits,
    ModelAssist,
    verify_quote,
)
from data_platform.layer2_processing.m06_semantic_enrichment.composition import (
    build_semantic_enrichment_runtime,
)
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.db.unit_of_work import (
    InMemorySemanticUnitOfWorkFactory,
)
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.model.gemini import (
    GeminiDocumentReader,
)
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.upstream import (
    EntityPublicAdapter,
    NormalizationV1Bridge,
)
from data_platform.layer2_processing.m06_semantic_enrichment.ports.model import (
    DocumentReadingRequest,
    DocumentReadingResult,
)
from data_platform.layer2_processing.m06_semantic_enrichment.ports.policies import ModelProfile
from data_platform.layer2_processing.wiring.executors import SemanticEnrichmentStepExecutor
from tests.layer2_processing.m05_entity_resolution.unit.test_typed_resolution import (
    ORG,
    document,
    record,
)
from tests.layer2_processing.m06_semantic_enrichment.unit.test_rule_only_step import (
    NOW,
    _command,
    _World,
)

CASE = (
    "Ngày 04/09/2026, kế toán đối soát tiếp nhận hồ sơ QH-TKT-2026-000009 do khách",
    "QH-CUST-000001 liên hệ về đơn QH-ORD-2026-000009 trên QH-Market-A.",
    "Khách cho biết hàng nhận đúng mã nhưng cần đổi sang cỡ khác theo",
    "QH-RET-2026-v1. Điều này chưa đủ cơ sở để đóng hồ sơ.",
    "Khách nói sẽ yêu cầu hoàn tiền nếu không xử lý trong tuần.",
)
QUIET = (
    "Ngày 05/09/2026, nhân viên tiếp nhận hồ sơ QH-TKT-2026-000010 do khách",
    "QH-CUST-000002 liên hệ; ghi nhận được lập một lần theo thông tin hiện có.",
)


class FakeReader:
    """Answers like a well-behaved model, with one fabricated quote."""

    model_name = "fake-flash"
    profile_digest = "f" * 64

    def __init__(self, results: list[DocumentReadingResult] | None = None) -> None:
        self.calls: list[DocumentReadingRequest] = []
        self.results = results or []

    def read_document(self, request: DocumentReadingRequest) -> DocumentReadingResult:
        self.calls.append(request)
        if self.results:
            return self.results.pop(0)
        return DocumentReadingResult(
            "RESPONDED",
            payload={
                "document_type": {"code": "CASE_NOTE", "line": 1},
                "topics": [
                    {"code": "SIZE_EXCHANGE", "line": 3, "quote": "cần đổi sang cỡ khác"},
                    {"code": "REFUND", "line": 5, "quote": "yêu cầu hoàn tiền"},
                    {"code": "QUALITY_ISSUE", "line": 2, "quote": "hàng bị rách nặng"},
                ],
                "claims": [
                    {
                        "predicate": "CASE_CLOSABLE",
                        "polarity": "NEGATIVE",
                        "modality": "FACT",
                        "line": 4,
                        "quote": "chưa đủ cơ sở để đóng hồ sơ",
                    }
                ],
                "summary": "Khách đề nghị đổi cỡ; hồ sơ chưa thể đóng.",
            },
            input_tokens=900,
            output_tokens=120,
        )


class ModelWorld(_World):
    def __init__(self, reader: FakeReader, limits: AssistLimits | None = None) -> None:
        super().__init__()
        self.reader = reader
        self.sleeps: list[float] = []
        self.assist = ModelAssist(
            reader,
            InMemorySemanticUnitOfWorkFactory(),
            limits=limits or AssistLimits(requests_per_minute=60),
            sleep=self.sleeps.append,
            now=lambda: NOW,
        )
        self.semantic = build_semantic_enrichment_runtime(
            uow_factory=self.semantic.uow_factory,
            normalization=NormalizationV1Bridge(self.m04.resolve, self.m04.read),
            registry=self.registry,
            entities=EntityPublicAdapter(self.resolution.reader_v2),
            clock=lambda: NOW,
            assist=self.assist,
        )
        self.executor = SemanticEnrichmentStepExecutor(
            self.semantic,
            self.registry,
            mode="SINGLE_AGENT",
            model_profile=lambda organization: (
                reader.profile_digest,
                ModelProfile(
                    organization,
                    "fake",
                    "fake",
                    "https://model.example",
                    "settings:key",
                    "1" * 64,
                    "2" * 64,
                    "3" * 64,
                    60,
                    0,
                ),
            ),
        )

    def effect(self, name: str, effect: str = "first") -> dict[str, Any]:
        command = _command(name, self.inputs[name], effect)
        with self.semantic.uow_factory() as uow:
            return uow.store.get("effects", ORG, command.semantic_effect_key)["summary"]


def _world(reader: FakeReader, limits: AssistLimits | None = None) -> ModelWorld:
    world = ModelWorld(reader, limits)
    world.resolve("customers", (record("channel_customers", customer_code="QH-CUST-000001"),))
    world.resolve("case", (document(*CASE),))
    world.resolve("quiet", (document(*QUIET),))
    world.resolve(
        "tickets",
        (
            record(
                "tickets",
                ticket_id="QH-TKT-0000001",
                customer_code="QH-CUST-000001",
                priority="HIGH",
                created_at="2026-09-06T13:21:56Z",
                first_response_at="2026-09-06T15:21:56Z",
            ),
        ),
    )
    return world


def _by_key(world: ModelWorld) -> dict[str, dict[str, Any]]:
    return {item["semantic_key"]: item for item in world.artifacts()}


def test_agreement_is_accepted_model_only_and_conflicts_go_to_review() -> None:
    world = _world(FakeReader())

    status = world.run("case")

    assert status.state == "SUCCEEDED"
    found = _by_key(world)
    size = found["document.topic.size_exchange"]
    assert size["disposition"]["state"] == "ACCEPTED"
    assert size["confidence"]["calibration_state"] == "CALIBRATED"
    assert "RULE_MODEL_AGREEMENT" in size["disposition"]["reason_codes"]
    assert size["binding"]["profile_digest"] == "f" * 64
    assert found["document.claim.case_closable"]["disposition"]["state"] == "ACCEPTED"
    refund = found["document.topic.refund"]
    # The REFUND rule ("hoàn tiền") also fires here: agreement.
    assert refund["disposition"]["state"] == "ACCEPTED"
    # Fabricated quote ("hàng bị rách nặng" is not on line 2) never becomes an artifact.
    assert "document.topic.quality_issue" not in found
    summary = found["document.summary"]
    assert summary["disposition"]["state"] == "REVIEW_REQUIRED"
    assert world.payload(summary)["processors"] == ["MODEL"]
    # Deterministic facts never wait for, nor depend on, the model.
    assert found["document.type"]["binding"]["profile_digest"] is None
    model = world.effect("case")["model"]
    assert model["calls"] == 1 and model["rejected_items"] == 1


def test_rule_signal_the_model_does_not_confirm_is_a_conflict() -> None:
    reader = FakeReader(
        [
            DocumentReadingResult(
                "RESPONDED",
                payload={
                    "document_type": {"code": "CASE_NOTE", "line": 1},
                    "topics": [],
                    "claims": [],
                    "summary": "",
                },
            )
        ]
    )
    world = _world(reader)
    world.run("case")

    found = _by_key(world)
    assert found["document.topic.size_exchange"]["disposition"]["state"] == "REVIEW_REQUIRED"
    assert (
        "RULE_MODEL_CONFLICT_REQUIRES_REVIEW"
        in found["document.topic.size_exchange"]["disposition"]["reason_codes"]
    )


def test_documents_without_reading_signals_and_records_never_call_the_model() -> None:
    reader = FakeReader()
    world = _world(reader)

    world.run("quiet")
    world.run("tickets")
    world.run("customers")

    assert reader.calls == []
    assert world.effect("quiet")["model"]["asked"] == 0


def test_a_rerun_reuses_the_cached_answer_without_spending_quota() -> None:
    reader = FakeReader()
    world = _world(reader)

    world.run("case")
    world.run("case", effect="replay")

    assert len(reader.calls) == 1
    assert world.effect("case", "replay")["model"]["cache_hits"] == 1


def test_daily_budget_exhaustion_falls_back_to_rules_and_the_step_still_succeeds() -> None:
    reader = FakeReader()
    world = _world(reader, AssistLimits(requests_per_minute=60, daily_request_limit=0))

    status = world.run("case")

    assert status.state == "SUCCEEDED"
    assert reader.calls == []
    found = _by_key(world)
    assert (
        "HEURISTIC_RULE_REQUIRES_REVIEW"
        in (found["document.topic.size_exchange"]["disposition"]["reason_codes"])
    )
    assert world.effect("case")["model"]["skipped_budget"] == 1


def test_rate_limit_waits_the_advised_delay_then_retries() -> None:
    reader = FakeReader([DocumentReadingResult("RATE_LIMITED", retry_after_seconds=7.0)])
    world = _world(reader)

    world.run("case")

    assert len(reader.calls) == 2
    assert 7.0 in world.sleeps
    assert _by_key(world)["document.topic.size_exchange"]["disposition"]["state"] == "ACCEPTED"


def test_provider_overload_backs_off_and_retries_before_falling_back() -> None:
    busy = DocumentReadingResult("UNAVAILABLE", reason_code="MODEL_SERVER_ERROR")
    reader = FakeReader([busy, busy])
    world = _world(reader)

    world.run("case")

    assert len(reader.calls) == 3
    assert sum(world.sleeps) >= 10.0 + 30.0  # backoff waits are sliced for heartbeats
    assert world.effect("case")["model"]["retries"] == 2
    assert _by_key(world)["document.topic.size_exchange"]["disposition"]["state"] == "ACCEPTED"


def test_persistent_overload_gives_the_document_to_the_rules() -> None:
    busy = DocumentReadingResult("UNAVAILABLE", reason_code="MODEL_SERVER_ERROR")
    reader = FakeReader([busy] * 4)
    world = _world(reader)

    status = world.run("case")

    assert status.state == "SUCCEEDED"
    assert len(reader.calls) == 4
    assert world.effect("case")["model"]["failures"] == 1


def test_quota_exhaustion_opens_the_circuit_for_later_documents() -> None:
    reader = FakeReader([DocumentReadingResult("QUOTA_EXHAUSTED", reason_code="MODEL_DAILY_QUOTA")])
    world = _world(reader)
    world.resolve("case2", (document(*CASE[:4], "Một dòng khác để nội dung khác."),))

    first = world.run("case")
    second = world.run("case2")

    assert first.state == second.state == "SUCCEEDED"
    assert len(reader.calls) == 1
    assert world.effect("case2")["model"]["skipped_circuit"] == 1


def test_quotes_are_verified_against_the_cited_line_only() -> None:
    lines = ("đầu dòng", "cần đổi sang cỡ", "khác theo chính sách")
    assert verify_quote(lines, 2, "cần đổi sang cỡ")
    assert verify_quote(lines, 2, "sang cỡ khác theo")  # straddles the next line
    assert not verify_quote(lines, 1, "cần đổi sang cỡ")
    assert not verify_quote(lines, 9, "đầu dòng")
    assert not verify_quote(lines, 1, "đầu")  # too short to be evidence


# -- Gemini adapter ------------------------------------------------------------------

REQUEST = DocumentReadingRequest(
    organization_id=ORG,
    request_key="0" * 64,
    numbered_lines=("L1: cần đổi sang cỡ khác",),
    document_types=("CASE_NOTE",),
    topics=(("SIZE_EXCHANGE", "đổi cỡ"),),
    claims=(("CASE_CLOSABLE", "đóng hồ sơ"),),
)


def _reader(handler: Any) -> GeminiDocumentReader:
    return GeminiDocumentReader(
        api_key=lambda: "test-key",
        model="gemini-3.8-flash",
        transport=httpx.MockTransport(handler),
    )


def _ok(payload: dict[str, Any]) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "candidates": [
                {"content": {"parts": [{"text": json.dumps(payload)}]}, "finishReason": "STOP"}
            ],
            "usageMetadata": {"promptTokenCount": 50, "candidatesTokenCount": 20},
        },
    )


def test_gemini_adapter_sends_schema_and_key_header_and_parses_json() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _ok({"document_type": {"code": "CASE_NOTE", "line": 1}, "topics": [], "claims": []})

    result = _reader(handler).read_document(REQUEST)

    assert result.state == "RESPONDED" and result.input_tokens == 50
    body = json.loads(seen[0].content)
    assert seen[0].headers["x-goog-api-key"] == "test-key"
    assert "key=" not in str(seen[0].url)
    assert seen[0].url.path.endswith("/models/gemini-3.8-flash:generateContent")
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    assert body["generationConfig"]["responseJsonSchema"]["required"][0] == "document_type"
    assert "KHÔNG TIN CẬY" in body["systemInstruction"]["parts"][0]["text"]


def test_gemini_adapter_degrades_request_variants_on_rejected_fields() -> None:
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        if len(bodies) < 3:
            return httpx.Response(400, json={"error": {"message": "Invalid JSON payload"}})
        return _ok({"document_type": {"code": "CASE_NOTE", "line": 1}, "topics": [], "claims": []})

    result = _reader(handler).read_document(REQUEST)

    assert result.state == "RESPONDED"
    assert "thinkingConfig" in bodies[0]["generationConfig"]
    assert "thinkingConfig" not in bodies[1]["generationConfig"]
    assert "responseJsonSchema" not in bodies[2]["generationConfig"]
    assert "JSON SCHEMA" in bodies[2]["contents"][0]["parts"][0]["text"]


@pytest.mark.parametrize(
    ("status", "body", "state", "reason"),
    [
        (
            429,
            {
                "error": {
                    "details": [
                        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "12s"}
                    ]
                }
            },
            "RATE_LIMITED",
            "MODEL_RATE_LIMITED",
        ),
        (
            429,
            {"error": {"message": "Quota exceeded for GenerateRequestsPerDay"}},
            "QUOTA_EXHAUSTED",
            "MODEL_DAILY_QUOTA",
        ),
        (
            400,
            {"error": {"message": "API key not valid. Please pass a valid API key."}},
            "FAILED",
            "MODEL_AUTH_REJECTED",
        ),
        (404, {"error": {"message": "model not found"}}, "FAILED", "MODEL_NOT_FOUND"),
        (503, {"error": {"message": "overloaded"}}, "UNAVAILABLE", "MODEL_SERVER_ERROR"),
    ],
)
def test_gemini_adapter_maps_provider_errors(
    status: int, body: dict[str, Any], state: str, reason: str
) -> None:
    result = _reader(lambda _request: httpx.Response(status, json=body)).read_document(REQUEST)

    assert (result.state, result.reason_code) == (state, reason)
    if status == 429 and state == "RATE_LIMITED":
        assert result.retry_after_seconds == 12.0


def test_gemini_adapter_rejects_truncated_or_non_json_answers() -> None:
    truncated = httpx.Response(
        200,
        json={
            "candidates": [{"content": {"parts": [{"text": "{"}]}, "finishReason": "MAX_TOKENS"}]
        },
    )
    prose = httpx.Response(
        200,
        json={
            "candidates": [{"content": {"parts": [{"text": "xin chào"}]}, "finishReason": "STOP"}]
        },
    )
    assert _reader(lambda _r: truncated).read_document(REQUEST).reason_code == (
        "MODEL_FINISH_MAX_TOKENS"
    )
    assert _reader(lambda _r: prose).read_document(REQUEST).reason_code == "MODEL_BAD_JSON"


def test_summary_tiers_are_reported_per_step() -> None:
    world = _world(FakeReader())
    world.run("case")
    tiers = Counter(world.effect("case")["by_tier"])
    assert tiers["CORROBORATED"] >= 3 and tiers["MODEL_ONLY"] >= 1


def test_gemini_transport_failures_are_classified_with_a_safe_detail() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    refused = _reader(refuse).read_document(REQUEST)
    assert refused.state == "UNAVAILABLE" and refused.reason_code == "MODEL_CONNECT_ERROR"
    assert refused.detail is not None and "ConnectError" in refused.detail
    assert "test-key" not in refused.detail
    timed_out = _reader(slow).read_document(REQUEST)
    assert timed_out.reason_code == "MODEL_TIMEOUT"


def test_gemini_rejects_a_malformed_key_before_any_request() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(500)

    reader = GeminiDocumentReader(
        api_key=lambda: "\ufeffkey with space",
        model="gemini-3.8-flash",
        transport=httpx.MockTransport(handler),
    )
    result = reader.read_document(REQUEST)
    assert result.reason_code == "MODEL_KEY_MALFORMED" and calls == []


def test_gemini_http_errors_carry_googles_message() -> None:
    def forbidden(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403, json={"error": {"status": "PERMISSION_DENIED", "message": "API disabled"}}
        )

    result = _reader(forbidden).read_document(REQUEST)
    assert result.reason_code == "MODEL_AUTH_REJECTED"
    assert result.detail == "HTTP 403 PERMISSION_DENIED: API disabled"
