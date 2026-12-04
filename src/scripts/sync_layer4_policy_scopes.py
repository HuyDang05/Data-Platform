"""Point the Layer 4 access policy at the scopes Layer 3 currently serves.

A fresh run publishes new lineage roots, i.e. new ``run-lineage:<root>`` scope keys, and the
policy grants exact scope keys on purpose (no wildcard). This script replaces each organization's
``grants.scopes`` with the scopes whose Layer 3 head is published now and raises ``revision``.

Reads ``layer3_catalog.m04_current_heads`` only; writes nothing but the local policy file, and
only with ``--apply``. Restart ``src/scripts/dev_management.py`` afterwards (the API reads the file
once at start).

    uv run python src/scripts/sync_layer4_policy_scopes.py            # dry run: show the change
    uv run python src/scripts/sync_layer4_policy_scopes.py --apply    # write the policy file
"""

from __future__ import annotations

import argparse
import copy
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

DEFAULT_POLICY = Path("src/config/layer4/access-policy.json")


def sync_scopes(
    document: Mapping[str, Any], served: Mapping[str, Sequence[str]]
) -> tuple[dict[str, Any], list[str]]:
    """The updated policy document and one line per changed organization (empty: unchanged).

    An organization with no served scope keeps its grants: an empty grant would deny every
    question, which is never what a sync should silently do.
    """
    updated = copy.deepcopy(dict(document))
    changes: list[str] = []
    for organization in updated.get("organizations", []):
        organization_id = str(organization["organization_id"])
        scopes = sorted(set(served.get(organization_id, ())))
        current = list(organization["grants"]["scopes"])
        if not scopes or scopes == sorted(current):
            continue
        organization["grants"]["scopes"] = scopes
        changes.append(f"{organization_id}: {current} -> {scopes}")
    if changes:
        updated["revision"] = int(updated["revision"]) + 1
    return updated, changes


def _served_scopes(organization_ids: Sequence[str]) -> dict[str, list[str]]:
    from sqlalchemy import create_engine, text
    from sqlalchemy.pool import NullPool

    from data_platform.foundation.infrastructure.configuration.settings import (
        EnvironmentConfiguration,
    )

    engine = create_engine(
        EnvironmentConfiguration().operational_database_url(),
        poolclass=NullPool,
        hide_parameters=True,
    )
    try:
        with engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT organization_id, scope_key FROM layer3_catalog.m04_current_heads "
                    "WHERE organization_id = ANY(:organizations) ORDER BY 1, 2"
                ),
                {"organizations": list(organization_ids)},
            ).all()
    finally:
        engine.dispose()
    served: dict[str, list[str]] = {}
    for organization_id, scope_key in rows:
        served.setdefault(str(organization_id), []).append(str(scope_key))
    return served


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--apply", action="store_true", help="write the policy file")
    arguments = parser.parse_args()
    document = json.loads(arguments.policy.read_text(encoding="utf-8"))
    organizations = [str(item["organization_id"]) for item in document["organizations"]]
    served = _served_scopes(organizations)
    updated, changes = sync_scopes(document, served)
    for organization_id in organizations:
        print(f"served_scopes[{organization_id}]={served.get(organization_id, [])}")
    if not changes:
        print("policy already grants the served scopes: nothing to do")
        return 0
    for line in changes:
        print("change", line)
    print(f"revision {document['revision']} -> {updated['revision']}")
    if not arguments.apply:
        print("mode=DRY_RUN (rerun with --apply, then restart src/scripts/dev_management.py)")
        return 0
    arguments.policy.write_text(
        json.dumps(updated, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"written {arguments.policy}; restart src/scripts/dev_management.py to load it")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
