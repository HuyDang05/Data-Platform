"""Owner policy file: strict load, deterministic checksum, PRE decisions and store-role mapping."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m08_access_policy.application import PreAuthorize
from data_platform.layer4_access.m08_access_policy.application.pre_authorize import (
    PreAuthorizeRequest,
)
from data_platform.layer4_access.m08_access_policy.infrastructure import (
    AccessPolicyFileV1,
    FilePolicyCatalog,
)
from data_platform.layer4_access.m08_access_policy.public.v1 import (
    TypedGrantSetV1,
    VerifiedPrincipalV1,
)

POLICY_FILE = Path("src/config/layer4/access-policy.json")
# The two runs the repository policy grants right now (src/scripts/sync_layer4_policy_scopes.py
# rewrites them after every fresh run), so the tests never pin an old run id.
FILE_SCOPE, MONGO_SCOPE = json.loads(POLICY_FILE.read_text(encoding="utf-8"))["organizations"][0][
    "grants"
]["scopes"]
NOW = datetime(2026, 11, 23, 12, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return NOW


def _raw() -> dict[str, Any]:
    return json.loads(POLICY_FILE.read_text(encoding="utf-8"))


def test_repository_policy_file_is_valid_and_fingerprinted() -> None:
    catalog = FilePolicyCatalog.load(POLICY_FILE)
    policy = catalog.policy_for("thesis-org")
    assert policy is not None and policy.source_kind == "OWNER"
    assert set(policy.grants.scopes) == {FILE_SCOPE, MONGO_SCOPE}
    assert policy.checksum.startswith("sha256:") and policy.revision == catalog.revision
    # The checksum names the exact policy text: reloading is stable, editing changes it.
    assert FilePolicyCatalog.load(POLICY_FILE).policy_for("thesis-org") == policy
    edited = _raw()
    edited["organizations"][0]["purposes"] = ["CUSTOMER_SUPPORT"]
    changed = FilePolicyCatalog(AccessPolicyFileV1.model_validate(edited))
    assert changed.policy_for("thesis-org").checksum != policy.checksum  # type: ignore[union-attr]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda raw: raw.update(unexpected=True),
        lambda raw: raw["organizations"][0]["grants"].update(scopes=[]),
        lambda raw: raw["organizations"].append(dict(raw["organizations"][0])),
        lambda raw: raw["organizations"][0].update(effective_until="2026-01-01T00:00:00Z"),
        lambda raw: raw["store_access"]["role_mappings"]["support_agent"].update(
            curated=["superuser"]
        ),
    ],
)
def test_invalid_policy_files_are_rejected(mutate: Any) -> None:
    raw = _raw()
    mutate(raw)
    with pytest.raises(ValidationError):
        AccessPolicyFileV1.model_validate(raw)


def test_store_roles_are_mapped_from_principal_roles_without_widening() -> None:
    access = FilePolicyCatalog.load(POLICY_FILE).store_access
    assert access.store_purpose == "ANALYTICS_READ"
    agent = access.roles_for(("support_agent", "unknown-role"))
    assert agent.curated == ("curated-reader",) and agent.vector == ("retrieval-reader",)
    assert agent.graph == ("GRAPH_READ",) and agent.pii is False
    steward = access.roles_for(("data_steward",))
    assert steward.pii is True
    none = access.roles_for(("guest",))
    assert none.curated == none.vector == none.graph == () and none.pii is False


def _principal(organization: str = "thesis-org") -> VerifiedPrincipalV1:
    return VerifiedPrincipalV1(
        principal_id="agent-1",
        organization_id=organization,
        roles=("support_agent",),
        authentication_method="SERVER_VERIFIED",
        verified_at=NOW,
    )


def _request(purpose: str, scopes: tuple[str, ...]) -> PreAuthorizeRequest:
    return PreAuthorizeRequest(
        request_id="req-1",
        attempt_id="att-1",
        attempt_number=1,
        organization_id="thesis-org",
        purpose=purpose,
        requested_grants=TypedGrantSetV1(scopes=scopes, modes=("STRUCTURED",)),
        snapshot_mode="CURRENT",
        manifest_ids=(),
        deadline_at=NOW + timedelta(seconds=5),
    )


def test_pre_authorization_uses_the_file_policy() -> None:
    pre = PreAuthorize(FilePolicyCatalog.load(POLICY_FILE), _Clock())
    decision, context, reason = asyncio.run(
        pre.execute(_principal(), _request("CUSTOMER_SUPPORT", (FILE_SCOPE, MONGO_SCOPE)))
    )
    assert decision is not None and decision.decision == "ALLOW_WITH_MASKING"
    assert context is not None and set(context.scopes) == {FILE_SCOPE, MONGO_SCOPE}
    assert context.policy_checksum == decision.policy.checksum
    assert set(context.obligation_ids) == {"mask-email", "mask-phone"}

    denied, no_context, reason = asyncio.run(
        pre.execute(_principal(), _request("MARKETING", (FILE_SCOPE,)))
    )
    assert denied is not None and denied.decision == "DENY" and no_context is None
    assert reason == "PURPOSE_DENIED"

    _, outside, reason = asyncio.run(
        pre.execute(_principal(), _request("CUSTOMER_SUPPORT", ("run-lineage:unknown",)))
    )
    assert outside is None and reason == "SCOPE_DENIED"
