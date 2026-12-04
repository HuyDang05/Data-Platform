"""Check the M06 document-reading model configuration with ONE small request.

Usage (from the repository root):

    .venv/Scripts/python.exe src/scripts/m06_model_check.py

Reads the same settings as the platform (.env), never prints the API key, and
reports whether the key, the model name and the JSON contract work.  It costs
exactly one model request of the daily quota.
"""

from __future__ import annotations

import json
import os
import sys
import time

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer2_processing.m06_semantic_enrichment.application.model_assist import (
    verify_quote,
)
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.model.gemini import (
    GeminiDocumentReader,
)
from data_platform.layer2_processing.m06_semantic_enrichment.ports.model import (
    DocumentReadingRequest,
)

SAMPLE = (
    "Ngày 03/09/2026, chuyên viên ngành hàng tiếp nhận hồ sơ QH-TKT-2026-000026 do",
    "khách QH-CUST-000026 liên hệ về đơn QH-ORD-2026-000026 trên QH-Market-B. Khách",
    "cho biết hàng nhận đúng mã nhưng cần đổi sang cỡ khác. Điều này chưa đủ cơ sở để đóng hồ sơ.",
)

_PROXY_VARIABLES = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
)


def main() -> int:
    settings = EnvironmentConfiguration()
    status = settings.m06_model_status()
    print(f"provider={settings.m06_model_provider} model={settings.m06_model_name} status={status}")
    if status == "DISABLED":
        print("Đặt DATA_PLATFORM_M06_MODEL_PROVIDER=gemini trong .env.")
        return 2
    if status == "KEY_MISSING":
        print(
            "Không đọc được key. Kiểm tra DATA_PLATFORM_M06_MODEL_API_KEY_FILE trỏ tới một file "
            "nằm trong DATA_PLATFORM_SECRET_ROOT và file chỉ chứa key."
        )
        return 2
    key = settings.m06_model_api_key()
    if key is None:
        return 2
    value = key.get_secret_value()
    # Shape only - never the key itself.
    print(
        f"key: length={len(value)} ascii={value.isascii()} "
        f"prefix_AIza={value.startswith('AIza')} "
        f"whitespace={any(ch.isspace() for ch in value)}"
    )
    proxies = [name for name in _PROXY_VARIABLES if os.environ.get(name)]
    print(
        f"endpoint={settings.m06_model_endpoint} timeout={settings.m06_model_timeout_seconds}s "
        f"proxy_env={proxies or 'none'}"
    )
    reader = GeminiDocumentReader(
        api_key=key.get_secret_value,
        model=settings.m06_model_name,
        endpoint=settings.m06_model_endpoint,
        timeout_seconds=settings.m06_model_timeout_seconds,
        thinking_level=settings.m06_model_thinking_level,
    )
    request = DocumentReadingRequest(
        organization_id="model-check",
        request_key="0" * 64,
        numbered_lines=tuple(f"L{index}: {line}" for index, line in enumerate(SAMPLE, 1)),
        document_types=("CASE_NOTE", "POLICY_REVIEW_NOTE"),
        topics=(("SIZE_EXCHANGE", "Khách muốn đổi cỡ/size sản phẩm"), ("REFUND", "Hoàn tiền")),
        claims=(("CASE_CLOSABLE", "Hồ sơ đã đủ cơ sở để đóng hay chưa (NEGATIVE = chưa đủ)"),),
        rule_hints=("rule_topic=SIZE_EXCHANGE",),
    )
    started = time.monotonic()
    result = reader.read_document(request)
    print(
        f"state={result.state} reason={result.reason_code} "
        f"tokens_in={result.input_tokens} tokens_out={result.output_tokens} "
        f"elapsed={time.monotonic() - started:.1f}s"
    )
    if result.detail:
        print(f"detail: {result.detail}")
    if result.payload is None:
        return 1
    print(json.dumps(result.payload, ensure_ascii=False, indent=2))
    found: list[object] = []
    for field in ("topics", "claims"):
        entries = result.payload.get(field)
        if isinstance(entries, list):
            found.extend(entries)
    verified = [
        item
        for item in found
        if isinstance(item, dict)
        and verify_quote(SAMPLE, int(item.get("line", 0) or 0), str(item.get("quote", "")))
    ]
    print(f"trích dẫn kiểm chứng được: {len(verified)}")
    return 0 if verified else 1


if __name__ == "__main__":
    sys.exit(main())
