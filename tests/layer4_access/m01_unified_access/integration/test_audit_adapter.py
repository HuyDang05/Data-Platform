import asyncio
import json
from pathlib import Path

import pytest

from data_platform.layer4_access.m01_unified_access.domain.errors import AuditUnavailable
from data_platform.layer4_access.m01_unified_access.infrastructure.audit import (
    AcknowledgedAuditAdapter,
)
from data_platform.layer4_access.m01_unified_access.public.v1 import KnowledgeAccessAuditMetadataV1


def event() -> KnowledgeAccessAuditMetadataV1:
    payload = json.loads(
        Path("specs/l4-m01-unified-access/contracts/examples/audit-metadata-v1.json").read_text(
            encoding="utf-8"
        )
    )
    return KnowledgeAccessAuditMetadataV1.model_validate(payload)


def test_audit_requires_positive_acknowledgement() -> None:
    async def accept(value: KnowledgeAccessAuditMetadataV1) -> bool:
        return True

    asyncio.run(AcknowledgedAuditAdapter(accept).append_and_acknowledge(event()))

    async def reject(value: KnowledgeAccessAuditMetadataV1) -> bool:
        return False

    with pytest.raises(AuditUnavailable):
        asyncio.run(AcknowledgedAuditAdapter(reject).append_and_acknowledge(event()))
