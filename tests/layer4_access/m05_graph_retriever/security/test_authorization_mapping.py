"""M08 authorization mapping is lossless and narrowing-only."""

import pytest

from data_platform.layer4_access.m05_graph_retriever.domain.capabilities import ProofState
from data_platform.layer4_access.m05_graph_retriever.infrastructure.m08_context import (
    authorization_from_public,
    proofs_from_public,
)
from tests.layer4_access.support.graph_retriever_support import public_request


@pytest.mark.security
def test_context_and_every_filter_proof_are_preserved() -> None:
    request = public_request()
    authorization = authorization_from_public(request.authorization)
    proofs = proofs_from_public(request.filter_proofs)
    assert authorization.organization_id == request.organization_id
    assert authorization.policy.checksum == request.authorization.policy.checksum
    assert len(proofs) == len(request.filter_proofs)
    assert all(item.state is ProofState.SUPPORTED_PRE_TRAVERSAL for item in proofs)
