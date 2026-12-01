"""The policy scope sync follows the served Layer 3 heads and never silently empties a grant."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.sync_layer4_policy_scopes import DEFAULT_POLICY, sync_scopes

from data_platform.layer4_access.m08_access_policy.infrastructure.file_policy_catalog import (
    FilePolicyCatalog,
)


def _policy() -> dict[str, object]:
    return json.loads(DEFAULT_POLICY.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def test_new_scopes_replace_the_grant_and_raise_the_revision(tmp_path: Path) -> None:
    document = _policy()
    served = {"thesis-org": ["run-lineage:new-b", "run-lineage:new-a"]}
    updated, changes = sync_scopes(document, served)
    organization = updated["organizations"][0]
    assert organization["grants"]["scopes"] == ["run-lineage:new-a", "run-lineage:new-b"]
    assert updated["revision"] == int(document["revision"]) + 1  # type: ignore[call-overload]
    assert len(changes) == 1 and document != updated  # the input is not mutated
    target = tmp_path / "policy.json"
    target.write_text(json.dumps(updated), encoding="utf-8")
    assert FilePolicyCatalog.load(target).revision == updated["revision"]  # still a valid file


def test_unchanged_or_unserved_organizations_keep_their_grant() -> None:
    document = _policy()
    current = document["organizations"][0]["grants"]["scopes"]  # type: ignore[index]
    for served in ({"thesis-org": list(reversed(current))}, {}, {"other-org": ["x"]}):
        updated, changes = sync_scopes(document, served)
        assert changes == [] and updated == document
