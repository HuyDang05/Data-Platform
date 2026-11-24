"""Safe Layer 5 projection of Layer 2 capability state and localized reasons."""

from __future__ import annotations

from typing import Any

from data_platform.layer2.database_api_mcp_ingestion.public.v1 import (
    CAPABILITIES as M02_CAPABILITIES,
)
from data_platform.layer2.document_extraction.public.v1 import (
    CAPABILITIES as M03_CAPABILITIES,
)

REASON_MESSAGES_VI = {
    "L2-M05-REVIEW-NOT-FOUND": "Không tìm thấy yêu cầu duyệt này (có thể dữ liệu M05 đã thay đổi).",
    "L2-M05-REVIEW-ALREADY-DECIDED": (
        "Cặp này đã được quyết định trước đó với lựa chọn khác; quyết định là bất biến."
    ),
    "L2-M05-REVIEW-STALE": (
        "M05 đã đánh giá lại cặp này ở một lần chạy sau; hãy tải lại danh sách cần duyệt."
    ),
    "L2-M05-REVIEW-MERGE-NOT-SUPPORTED": (
        "Duyệt gộp hai thực thể cần quy trình merge có kiểm soát; hiện chỉ hỗ trợ từ chối."
    ),
    "L2-M05-REVIEW-RELATION-RULE-NOT-FOUND": (
        "Không còn quy tắc quan hệ tương ứng trong schema M05."
    ),
    "L2-M05-REVIEW-ENTITY-NOT-FOUND": "Một phía của cặp chưa thuộc thực thể nào.",
    "L2-M05-REVIEW-MEMBER-NOT-FOUND": "Không tìm thấy hồ sơ thành viên của cặp cần duyệt.",
    "L2-M05-REVIEW-CANDIDATE-UNKNOWN": "Không xác định được loại cặp ứng viên.",
    "L2-M05-REVIEW-SELF-RELATION": "Hai phía đã thuộc cùng một thực thể; không tạo quan hệ.",
    "L2-M05-REVIEW-ACTION-INVALID": "Hành động phải là APPROVE hoặc REJECT.",
    "L2-M06-RUNS-REQUIRED": "Hãy chọn ít nhất một tiến trình để chạy M06.",
    "L2-M06-RUN-NOT-FOUND": "Không tìm thấy tiến trình.",
    "L2-M06-SNAPSHOT-NOT-FOUND": "Không tìm thấy snapshot của tiến trình.",
    "L2-M06-WORK-NOT-CONFIGURED": "Tiến trình này không có bước M05/M06.",
    "L2-M06-ENTITY-RESOLUTION-INCOMPLETE": (
        "M05 của nguồn này chưa hoàn tất; M06 cần toàn bộ đồ thị thực thể trước khi chạy."
    ),
    "L2-M06-RUN-NOT-ELIGIBLE": "Tiến trình đang chạy theo chính sách không có cổng M06.",
    "L2-M06-RUN-NOT-ACTIVE": "Tiến trình không còn hoạt động.",
    "L2-M05-REFRESH-REQUIRES-FINISHED-RUN": (
        "Chỉ chạy lại M05 được khi tiến trình đã kết thúc (không còn bước đang chạy)."
    ),
    "L2-M06-INVALID-REQUEST": "Yêu cầu không hợp lệ.",
    "L2-M06-INVALID-RUN-ID": "Mã tiến trình không hợp lệ.",
    "L2-M06-NOT-CONFIGURED": "Runtime M06 chưa được cấu hình.",
    "L2-M06-CONFIGURATION-NOT-APPROVED": (
        "Context, policy hoặc schema của M06 chưa ở trạng thái APPROVED."
    ),
    "L2-M06-NORMALIZATION-INPUT-MISSING": "Bước M06 thiếu batch M04 đầu vào.",
    "L2-M06-EXECUTION-FAILED": "Bước M06 lỗi khi thực thi; xem log worker downstream.",
    "L2-M06-CONTRACT-FAILED": "Dữ liệu không thỏa hợp đồng M06; xem log worker downstream.",
    "L2-M06-PERSISTENCE-FAILED": "Không ghi được kết quả M06 vào cơ sở dữ liệu.",
    "L2-M07-RUNS-REQUIRED": "Hãy chọn ít nhất một tiến trình để chạy M07.",
    "L2-M07-RUN-NOT-FOUND": "Không tìm thấy tiến trình.",
    "L2-M07-SNAPSHOT-NOT-FOUND": "Không tìm thấy snapshot của tiến trình.",
    "L2-M07-NO-DOCUMENTS": (
        "Tiến trình này không có tài liệu; bước 1 của M07 chỉ chia đoạn tài liệu (PDF)."
    ),
    "L2-M07-WORK-NOT-CONFIGURED": "Tiến trình này không có bước M06/M07 cho tài liệu.",
    "L2-M07-SEMANTICS-INCOMPLETE": (
        "M06 của các tài liệu chưa hoàn tất; M07 cần kết quả M06 đã chấp nhận trước khi chạy."
    ),
    "L2-M07-RUN-NOT-ELIGIBLE": "Tiến trình đang chạy theo chính sách không có cổng M07.",
    "L2-M07-INVALID-RUN-ID": "Mã tiến trình không hợp lệ.",
    "L2-M07-NOT-CONFIGURED": "Runtime M07 chưa được cấu hình.",
    "L2-M07-NORMALIZATION-INPUT-MISSING": "Bước M07 thiếu batch M04 đầu vào.",
    "L2-M07-SEMANTIC-INPUT-MISSING": "Bước M07 (SEMANTIC_TEXT) thiếu batch M06 đầu vào.",
    "L2-M07-EXECUTION-FAILED": "Bước M07 lỗi khi thực thi; xem log worker downstream.",
    "L2-M07-CONTRACT-FAILED": "Dữ liệu không thỏa hợp đồng M07; xem log worker downstream.",
    "L2-M07-PERSISTENCE-FAILED": "Không ghi được kết quả M07 vào cơ sở dữ liệu.",
    "L2-M07-UPSTREAM-UNAVAILABLE": "Không đọc được dữ liệu M04/M06 cho bước M07.",
    "L2-M07-CHUNK-NOT-FOUND": "Không tìm thấy đoạn này.",
    "L2-M07-INVALID-REQUEST": "Yêu cầu không hợp lệ.",
    "L2-M02-ID-TYPE-MISMATCH": (
        "Kiểu _id thực tế của collection đã thay đổi so với manifest. "
        "Hãy chạy discovery và publish manifest mới; không cần sửa dữ liệu MongoDB."
    ),
    "L2-M02-BINDING-MISMATCH": (
        "Binding của asset không còn khớp manifest đã publish. Hãy kiểm tra source, "
        "chạy discovery và publish manifest mới trước khi chạy lại Layer 2."
    ),
    "L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED": (
        "Ki\u1ec3u ngu\u1ed3n d\u1eef li\u1ec7u n\u00e0y "
        "ch\u01b0a \u0111\u01b0\u1ee3c h\u1ed7 tr\u1ee3 x\u1eed l\u00fd "
        "trong phi\u00ean b\u1ea3n hi\u1ec7n t\u1ea1i v\u00e0 s\u1ebd "
        "\u0111\u01b0\u1ee3c ph\u00e1t tri\u1ec3n trong t\u01b0\u01a1ng lai."
    ),
    "L2-M03-OCR-NOT-AVAILABLE": (
        "\u0110\u1ecbnh d\u1ea1ng/nh\u00e1nh x\u1eed l\u00fd n\u00e0y "
        "ch\u01b0a \u0111\u01b0\u1ee3c h\u1ed7 tr\u1ee3 trong phi\u00ean "
        "b\u1ea3n hi\u1ec7n t\u1ea1i."
    ),
    "L2-M03-EXTRACTION-ROUTE-NOT-IMPLEMENTED": (
        "\u0110\u01b0\u1eddng tr\u00edch xu\u1ea5t t\u00e0i li\u1ec7u n\u00e0y "
        "ch\u01b0a \u0111\u01b0\u1ee3c tri\u1ec3n khai."
    ),
    "L2-EMBEDDING-PROFILE-MISSING": "Chưa cấu hình embedding profile bất biến cho M07.",
    "TEST_FAKE_NOT_REAL": (
        "Profile TEST_FAKE chỉ dùng cho kiểm thử, không phải khả năng model thật."
    ),
}

MODULE_NAMES = {
    "L2-M01": "Processing workflow",
    "L2-M02": "Database/API/MCP ingestion",
    "L2-M03": "Document extraction",
    "L2-M04": "Cleaning and normalization",
    "L2-M05": "Entity resolution",
    "L2-M06": "Semantic extraction",
    "L2-M07": "Chunking and embedding",
    "L2-M08": "Quality, review and publication",
}


def _module_statuses(runtime: dict[str, dict[str, object]]) -> dict[str, dict[str, object]]:
    """Build the canonical status view without conflating code and deployment state."""
    statuses: dict[str, dict[str, object]] = {}
    for module_id, display_name in MODULE_NAMES.items():
        snapshot = runtime.get(module_id, {})
        runtime_state = str(snapshot.get("state", "NOT_CONFIGURED"))
        statuses[module_id] = {
            "module_id": module_id,
            "display_name": display_name,
            # All eight module packages, public contracts and runtime bindings exist.
            "implementation_status": "IMPLEMENTED",
            # Runtime availability is deliberately independent from implementation.
            "runtime_status": runtime_state,
            "configured": bool(snapshot.get("configured", False)),
            "worker_ready": bool(snapshot.get("worker_ready", False)),
            # Automated local verification is not a production acceptance claim.
            "verification_status": "LOCAL_AUTOMATED_VERIFIED",
            "production_status": "PENDING_LIVE_EVIDENCE",
            "blocking_reason": snapshot.get("blocking_reason"),
            "required_action": snapshot.get("required_action"),
        }
    return statuses


def project_layer2_capabilities(
    runtime: dict[str, dict[str, object]] | None = None,
    quality: dict[str, bool] | None = None,
) -> dict[str, object]:
    runtime = runtime or {}
    quality = quality or {}
    m06: dict[str, Any] = dict(runtime.get("L2-M06", {}))
    m07: dict[str, Any] = dict(runtime.get("L2-M07", {}))
    m08: dict[str, Any] = dict(runtime.get("L2-M08", {}))
    m07_ready = bool(m07.get("worker_ready", False))
    m08_ready = bool(m08.get("worker_ready", False))
    m07_blocker = m07.get("blocking_reason")
    m07_blockers = (
        [m07_blocker]
        if isinstance(m07_blocker, str) and m07_blocker
        else ([] if m07_ready else ["L2-EMBEDDING-PROFILE-MISSING"])
    )
    m08["review_commands_ready"] = quality.get("review_commands_ready", False)
    m08["publication_commands_ready"] = quality.get("publication_commands_ready", False)
    return {
        "status_schema_version": "2.0",
        "module_statuses": _module_statuses(runtime),
        "status_legend": {
            "implementation_status": "Whether executable source code and public contracts exist.",
            "runtime_status": "Whether the current process has the module configured and ready.",
            "verification_status": "The strongest verification evidence currently recorded.",
            "production_status": "Whether owner-supplied live acceptance evidence is complete.",
        },
        "modules": {
            "L2-M02": [item.model_dump(mode="json") for item in M02_CAPABILITIES],
            "L2-M03": [item.model_dump(mode="json") for item in M03_CAPABILITIES],
            "L2-M06": m06,
            "L2-M07": {
                **m07,  # type: ignore[dict-item]  # mixed-value JSON payload
                "available": m07_ready,
                "execution_kind": None,
                "chunk_counts": {},
                "embedding_counts": {},
                "profile_ref": None,
                "blocking_reasons": m07_blockers,
                "final_publication_available": m07_ready
                and quality.get("publication_commands_ready", False),
            },
            "L2-M08": {
                **m08,  # type: ignore[dict-item]  # mixed-value JSON payload
                "available": m08_ready,
                "quality_bundle_configured": bool(m08.get("configured", False))
                and quality.get("review_commands_ready", False),
                "critic_execution_kind": None,
                "publication_environment_kind": (
                    "CONFIGURED"
                    if quality.get("publication_commands_ready", False)
                    else "UNCONFIGURED"
                ),
                "blocking_reasons": [
                    reason
                    for reason in (m08.get("blocking_reason"),)
                    if isinstance(reason, str) and reason
                ],
                "final_publication_available": m08_ready
                and quality.get("publication_commands_ready", False),
            },
        },
        "reason_messages_vi": dict(REASON_MESSAGES_VI),
    }


__all__ = ["MODULE_NAMES", "REASON_MESSAGES_VI", "project_layer2_capabilities"]
