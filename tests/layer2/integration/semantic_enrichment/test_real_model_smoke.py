from __future__ import annotations

import os
from hashlib import sha256
from pathlib import Path

import pytest

from data_platform.layer2.semantic_enrichment.infrastructure.model import (
    BoundedModelRunner,
    ExecutionMode,
    HttpModelAdapter,
)
from data_platform.layer2.semantic_enrichment.infrastructure.runtime_profile import (
    load_m06_runtime_profile,
)
from data_platform.layer2.semantic_enrichment.ports.model import ModelRequest


@pytest.mark.skipif(
    not os.getenv("M06_REAL_MODEL_PROFILE"),
    reason="blocked: pinned real M06 model profile is not configured",
)
def test_pinned_real_generator_and_critic_usage_is_bounded(tmp_path: Path) -> None:
    expected_digest = os.environ.get("M06_REAL_MODEL_PROFILE_SHA256")
    if not expected_digest:
        pytest.fail("configured M06 profile requires M06_REAL_MODEL_PROFILE_SHA256")
    profile = load_m06_runtime_profile(
        Path(os.environ["M06_REAL_MODEL_PROFILE"]), expected_digest=expected_digest
    )
    if "MULTI_AGENT_BOUNDED" not in profile.enabled_modes:
        pytest.fail("configured M06 profile does not enable the bounded generator/critic mode")
    staged: dict[str, bytes] = {}

    def resolve_secret(reference: str) -> str:
        if Path(reference).resolve() != profile.secret_ref.resolve():
            raise PermissionError("unbound M06 secret reference")
        return profile.secret_ref.read_text(encoding="utf-8").strip()

    def stage_response(_: str, payload: bytes, checksum: str) -> str:
        if sha256(payload).hexdigest() != checksum:
            raise ValueError("M06 staged response checksum mismatch")
        staged[checksum] = payload
        return f"m06-response:{checksum}"

    adapter = HttpModelAdapter(profile.as_model_profile(), resolve_secret, stage_response)
    runner = BoundedModelRunner(adapter, maximum_calls=profile.maximum_calls)
    requests = tuple(
        ModelRequest(
            organization_id=profile.organization_id,
            request_key=f"p5-real-{role}",
            generation=1,
            profile_digest=profile.model_digest,
            masked_context_ref="p5-synthetic-masked-context",
            masked_context_checksum=sha256(b"p5-synthetic-masked-context").hexdigest(),
            evidence_refs=("p5-synthetic-evidence",),
            policy_refs=(profile.policy_root, profile.schema_root, profile.calibration_root, role),
            input_token_limit=profile.input_token_limit,
            output_token_limit=profile.output_token_limit,
        )
        for role in ("GENERATOR", "CRITIC")
    )
    results = runner.run(ExecutionMode.MULTI_AGENT, requests)
    assert len(results) == 2
    for result in results:
        assert result.state == "RESPONDED"
        assert result.response_checksum in staged
        assert result.input_tokens <= profile.input_token_limit
        assert result.output_tokens <= profile.output_token_limit
        assert result.cost_microunits <= profile.cost_ceiling_microunits
