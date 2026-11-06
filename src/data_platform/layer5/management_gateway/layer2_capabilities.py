"""Safe Layer 5 projection of Layer 2 capability state and localized reasons."""

from __future__ import annotations

from data_platform.layer2.database_api_mcp_ingestion.public.v1 import (
    CAPABILITIES as M02_CAPABILITIES,
)
from data_platform.layer2.document_extraction.public.v1 import (
    CAPABILITIES as M03_CAPABILITIES,
)

REASON_MESSAGES_VI = {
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


def project_layer2_capabilities() -> dict[str, object]:
    return {
        "modules": {
            "L2-M02": [item.model_dump(mode="json") for item in M02_CAPABILITIES],
            "L2-M03": [item.model_dump(mode="json") for item in M03_CAPABILITIES],
            "L2-M07": {
                "available": False,
                "execution_kind": None,
                "chunk_counts": {},
                "embedding_counts": {},
                "profile_ref": None,
                "blocking_reasons": ["L2-EMBEDDING-PROFILE-MISSING"],
                "final_publication_available": False,
            },
            "L2-M08": {
                "available": False,
                "quality_bundle_configured": False,
                "critic_execution_kind": "DISABLED",
                "publication_environment_kind": "UNCONFIGURED",
                "blocking_reasons": ["L2-QUALITY-RULE-BUNDLE-MISSING", "L2-PUBLICATION-V3-MISSING"],
                "final_publication_available": False,
            },
        },
        "reason_messages_vi": dict(REASON_MESSAGES_VI),
    }


__all__ = ["REASON_MESSAGES_VI", "project_layer2_capabilities"]
