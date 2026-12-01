from pathlib import Path

import pytest

from data_platform.layer4_access.m04_semantic_retriever.domain.errors import DependencyError
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from data_platform.layer4_access.m04_semantic_retriever.infrastructure.m02_plan import (
    to_execution_context,
)
from data_platform.layer4_access.m04_semantic_retriever.infrastructure.query_preparation import (
    ContractPreparationAdapter,
    UnavailablePreparationAdapter,
)
from tests.layer4_access.support.semantic_retriever_support import FakePreparation, P, make_request


def test_unavailable_adapter_fails_with_safe_not_ready() -> None:
    context, capabilities = to_execution_context(make_request())
    with pytest.raises(DependencyError) as caught:
        UnavailablePreparationAdapter().prepare(context.query, capabilities[Modality.LEXICAL])
    assert "contract" in str(caught.value)


def test_contract_adapter_requires_exact_accepted_checksum() -> None:
    context, capabilities = to_execution_context(make_request())
    capability = capabilities[Modality.LEXICAL]
    producer = FakePreparation()
    disabled = ContractPreparationAdapter(producer.prepare, P, enabled=False)
    with pytest.raises(DependencyError):
        disabled.prepare(context.query, capability)
    enabled = ContractPreparationAdapter(producer.prepare, P, enabled=True)
    prepared = enabled.prepare(context.query, capability)
    assert prepared.profile_root == capability.profile_root


def test_adapter_source_has_no_private_l2_evaluator_or_external_provider() -> None:
    source = Path(
        "src/data_platform/layer4_access/m04_semantic_retriever/infrastructure/query_preparation.py"
    ).read_text(encoding="utf-8")
    assert "layer2" not in source
    assert "sentence_transformers" not in source
    assert "httpx" not in source
