import pytest

from data_platform.layer2.cleaning_normalization.infrastructure.upstream_readers import (
    require_supported_raw_payload_kind,
)
from data_platform.layer2.database_api_mcp_ingestion.public.v1 import CAPABILITIES as M02
from data_platform.layer2.document_extraction.public.v1 import CAPABILITIES as M03
from data_platform.layer5.management_gateway.api import create_management_router
from data_platform.layer5.management_gateway.layer2_capabilities import (
    project_layer2_capabilities,
)


def test_capability_matrices_are_safe_and_visible_to_layer5() -> None:
    assert {item.route.value: item.status.value for item in M02} == {
        "MONGODB": "IMPLEMENTED",
        "POSTGRESQL": "PLANNED_NOT_IMPLEMENTED",
        "REST_OPENAPI": "PLANNED_NOT_IMPLEMENTED",
        "MCP_READ_ONLY": "PLANNED_NOT_IMPLEMENTED",
    }
    assert any(item.reason_code == "L2-M03-OCR-NOT-AVAILABLE" for item in M03)
    projection = project_layer2_capabilities()
    assert projection["status_schema_version"] == "2.0"
    statuses = projection["module_statuses"]
    assert set(statuses) == {f"L2-M{number:02d}" for number in range(1, 9)}
    assert {status["implementation_status"] for status in statuses.values()} == {
        "IMPLEMENTED"
    }
    assert statuses["L2-M08"]["runtime_status"] == "NOT_CONFIGURED"
    assert statuses["L2-M08"]["production_status"] == "PENDING_LIVE_EVIDENCE"
    assert projection["reason_messages_vi"]["L2-M03-OCR-NOT-AVAILABLE"]
    assert "L2-M02" in projection["modules"] and "L2-M03" in projection["modules"]
    assert any(
        route.path == "/api/management/v1/layer2/capabilities"
        for route in create_management_router().routes
    )


def test_m04_rejects_future_payload_without_guessing_normalization() -> None:
    require_supported_raw_payload_kind("BSON_DOCUMENT")
    for payload_kind in ("SQL_ROW", "REST_ITEM", "MCP_RESULT"):
        with pytest.raises(ValueError, match="L2-M04-RAW-PAYLOAD-KIND-NOT-SUPPORTED"):
            require_supported_raw_payload_kind(payload_kind)


def test_extended_capabilities_keep_runtime_and_publication_readiness_distinct() -> None:
    projection = project_layer2_capabilities(
        {
            "L2-M07": {"implemented": True, "configured": True, "worker_ready": True},
            "L2-M08": {"implemented": True, "configured": True, "worker_ready": False},
        },
        {"review_commands_ready": True, "publication_commands_ready": True},
    )["modules"]
    assert projection["L2-M07"]["blocking_reasons"] == []
    assert projection["L2-M07"]["final_publication_available"] is True
    assert projection["L2-M08"]["quality_bundle_configured"] is True
    assert projection["L2-M08"]["final_publication_available"] is False


def test_module_status_does_not_downgrade_implemented_code_when_runtime_is_unconfigured() -> None:
    projection = project_layer2_capabilities(
        {"L2-M06": {"state": "NOT_CONFIGURED", "configured": False, "worker_ready": False}}
    )
    status = projection["module_statuses"]["L2-M06"]
    assert status["implementation_status"] == "IMPLEMENTED"
    assert status["runtime_status"] == "NOT_CONFIGURED"
    assert status["configured"] is False
