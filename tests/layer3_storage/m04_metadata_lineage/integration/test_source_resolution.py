"""L3-M04 resolves the Layer 1 provenance of planned source references (lineage VERIFIED).

Regression: planning recorded every source reference as UNRESOLVED with a comment that Layer 1
would resolve it "later", which never happened, so every lineage stayed PARTIAL.
"""

from collections.abc import Iterator, Mapping, Sequence
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, insert, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer3_storage.m04_metadata_lineage.application.commands.resolve_sources import (
    ResolveSourceReferences,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.lineage_nodes import _node
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import (
    SOURCE_REFERENCES,
    Base,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.source_references import (
    SqlSourceReferenceStore,
)

pytestmark = pytest.mark.integration
NOW = datetime(2026, 11, 29, tzinfo=UTC)


@pytest.fixture
def sessions() -> Iterator[sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    ).execution_options(schema_translate_map={"layer3_catalog": None})
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()


def _reference(org: str, reference_id: str) -> dict[str, object]:
    return {
        "organization_id": org,
        "source_reference_id": reference_id,
        "reference_version": 1,
        "reference_checksum": "c" * 64,
        "provider": "UNRESOLVED",
        "source_asset_id": reference_id,
        "availability": {"provider_identity": "NOT_PROVIDED"},
        "safe_values": {},
        "verified_at": None,
    }


def test_known_assets_are_resolved_and_unknown_ones_stay_unresolved(
    sessions: sessionmaker[Session],
) -> None:
    with sessions.begin() as session:
        session.execute(
            insert(SOURCE_REFERENCES),
            [_reference("org-a", "asset-1"), _reference("org-a", "asset-2")],
        )
    calls: list[tuple[str, tuple[str, ...]]] = []

    def layer1(org: str, ids: Sequence[str]) -> Mapping[str, Mapping[str, str]]:
        calls.append((org, tuple(ids)))
        known = {
            "asset-1": {
                "connector": "mongodb-atlas",
                "data_kind": "MONGODB_DOCUMENTS",
                "source_id": "s-1",
                "manifest_id": "m-1",
                "manifest_version": "1",
                "secret_path": "never copied",
            }
        }
        return {key: value for key, value in known.items() if key in ids}

    use_case = ResolveSourceReferences(SqlSourceReferenceStore(sessions), layer1, clock=lambda: NOW)
    assert use_case.execute() == {"scanned": 2, "resolved": 1, "unresolved": 1}
    assert calls == [("org-a", ("asset-1", "asset-2"))]
    with sessions() as session:
        rows = {
            row.source_reference_id: row for row in session.execute(select(SOURCE_REFERENCES)).all()
        }
    resolved, pending = rows["asset-1"], rows["asset-2"]
    assert resolved.provider == "mongodb-atlas"
    assert resolved.verified_at is not None
    assert "secret_path" not in resolved.safe_values
    assert resolved.safe_values["data_kind"] == "MONGODB_DOCUMENTS"
    assert pending.provider == "UNRESOLVED"
    # Rerun: only the still-unresolved reference is asked again; nothing is rewritten.
    assert use_case.execute() == {"scanned": 1, "resolved": 0, "unresolved": 1}


def test_a_resolved_source_is_a_verified_lineage_node() -> None:
    row = {
        "kind": "SOURCE_REFERENCE",
        "identity": "asset-1",
        "version": 1,
        "checksum": "c" * 64,
        "meta_a": "asset-1",
        "meta_b": None,
        "meta_c": None,
    }
    assert _node({**row, "state": "UNRESOLVED"}).state == "PARTIAL"  # type: ignore[arg-type,union-attr]
    assert _node({**row, "state": "mongodb-atlas"}).state == "VERIFIED"  # type: ignore[arg-type,union-attr]
