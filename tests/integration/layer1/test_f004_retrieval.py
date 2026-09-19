"""Lexical retrieval over indexed fixtures A-C."""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.ports.embedding_index import DisabledEmbeddingIndex
from data_platform.layer1.application.use_cases.retrieve_context import RetrieveContext
from data_platform.layer1.contracts.v4.context import RetrieveContextRequest
from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalDataType,
    CanonicalMetadata,
    DataAsset,
    DeclaredTypeIdentity,
    ExternalIdentity,
    ObservationStatus,
    SchemaField,
)
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f004_indexing import (
    FIXTURES,
    NOW,
    SOURCE_ID,
    TENANT,
    _content,
    _executor,
    _metadata,
    _Repo,
    _running,
    _Unit,
    _Version,
)


@dataclass
class _RetrieveUnit(_Unit):
    packages: list[dict[str, object]] = field(default_factory=list)

    def list_current_index_snapshot_ids(self, tenant_id: str) -> tuple[UUID, ...]:
        del tenant_id
        return tuple(
            item["index"].current_index_snapshot_id
            for item in self.persisted
            if item["index"].current_index_snapshot_id is not None
        )

    def list_published_index_chunks(
        self,
        tenant_id: str,
        terms: object,
    ) -> tuple[tuple[object, object, str], ...]:
        del tenant_id, terms
        hits: list[tuple[object, object, str]] = []
        for item in self.persisted:
            index = item["index"]
            asset = self.assets[index.document_asset_id]
            for chunk in item["chunks"]:
                hits.append((chunk, index.document_role, asset.display_name))
        return tuple(hits)

    def persist_retrieval_package(self, **kwargs: object) -> None:
        self.packages.append(kwargs)

    def get_context_package_payload(
        self, tenant_id: str, package_id: UUID
    ) -> dict[str, object] | None:
        for item in self.packages:
            if item["package_id"] == package_id and item["tenant_id"] == tenant_id:
                payload = item["payload"]
                return dict(payload) if isinstance(payload, dict) else None
        return None


def _table(
    name: str, schema: str, database: str, field_name: str
) -> tuple[DataAsset, CanonicalMetadata]:
    identity = ExternalIdentity(database, schema, name)
    metadata = CanonicalMetadata(
        asset_type=AssetType.TABLE,
        identity=identity,
        object_comment=name,
        fields=(
            SchemaField(
                name=field_name,
                ordinal_position=1,
                source_datatype="text",
                declared_type_identity=DeclaredTypeIdentity("pg_catalog", "text"),
                canonical_datatype=CanonicalDataType.STRING,
                nullable=True,
            ),
        ),
        relationships=(),
    )
    asset = DataAsset(
        id=uuid4(),
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        external_identity=identity,
        external_identity_fingerprint="c" * 64,
        display_name=name,
        asset_type=AssetType.TABLE,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=uuid4(),
        current_version_number=1,
        current_fingerprint="d" * 64,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=uuid4(),
        row_version=1,
    )
    return asset, metadata


def _index_corpus(unit: _RetrieveUnit) -> None:
    inventory = (
        (
            FIXTURES / "data-dictionary-payroll.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
        (FIXTURES / "return-policy-sop.pdf", "application/pdf"),
        (FIXTURES / "customer-360-srs.md", "text/markdown"),
    )
    contents: dict = {}
    for path, mime in inventory:
        asset_id = uuid4()
        asset, content, checksum = _content(asset_id, path, mime)
        unit.assets[asset_id] = asset
        unit.versions[asset_id] = (_Version(1, _metadata(path.name, mime, checksum)),)
        contents[asset_id] = content
        run, message = _running(asset_id, checksum)
        outcome = _executor(unit, contents).execute(run, message)
        assert outcome.status == "succeeded"


@pytest.mark.integration
def test_lexical_retrieve_gold_queries_and_warning() -> None:
    table, metadata = _table("tbl_24", "public", "ERP_DB", "ma_nv")
    unit = _RetrieveUnit({table.id: table}, {table.id: (_Version(1, metadata),)})
    _index_corpus(unit)
    retrieve = RetrieveContext(_Repo(unit), DisabledEmbeddingIndex(), FixedClock(NOW))
    context = AccessContext("f001-test", TENANT, "local-developer", uuid4())

    payroll = retrieve.execute(
        RetrieveContextRequest(target_asset_id=table.id, target_asset_version=1, query="ma_nv"),
        context=context,
    )
    assert payroll.retrieval_method == "LEXICAL_ONLY"
    assert "SEMANTIC_INDEX_UNAVAILABLE" in payroll.warnings
    top = "\n".join(item.excerpt for item in payroll.evidence[:3])
    assert "ma_nv" in top
    assert payroll.scores is not None
    assert payroll.scores.semantic is None

    fqn = retrieve.execute(
        RetrieveContextRequest(
            target_asset_id=table.id,
            target_asset_version=1,
            query="ERP_DB.public.tbl_24",
        ),
        context=context,
    )
    joined = "\n".join(item.excerpt for item in fqn.evidence[:8])
    assert "tbl_24" in joined or "ma_nv" in joined

    returns_asset, returns_meta = _table("returns", "public", "ERP_DB", "return_id")
    unit.assets[returns_asset.id] = returns_asset
    unit.versions[returns_asset.id] = (_Version(1, returns_meta),)
    sop = retrieve.execute(
        RetrieveContextRequest(
            target_asset_id=returns_asset.id,
            target_asset_version=1,
            query="điều kiện đổi trả",
        ),
        context=context,
    )
    sop_text = "\n".join(item.excerpt for item in sop.evidence[:8])
    assert "Dieu kien doi tra" in sop_text or "doi tra" in sop_text.casefold()
    assert sop.retrieval_method == "LEXICAL_ONLY"
