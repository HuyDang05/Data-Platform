"""Insert-only page repository with replay/conflict semantics and read projections (L3-M02)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, func, insert, select, tuple_, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m02_vector_index.domain.dense import DenseProfile
from data_platform.layer3_storage.m02_vector_index.domain.errors import (
    IntegrityConflict,
    RetryableStoreError,
)
from data_platform.layer3_storage.m02_vector_index.domain.identities import (
    ArtifactKey,
    ChunkKey,
    PageKey,
)
from data_platform.layer3_storage.m02_vector_index.domain.lexical import LexicalProfile
from data_platform.layer3_storage.m02_vector_index.domain.materialization import (
    ArtifactState,
    PageReceipt,
    VectorArtifactVersion,
)
from data_platform.layer3_storage.m02_vector_index.domain.membership import (
    CurrentScopeProjection,
    ManifestBinding,
    MembershipState,
)
from data_platform.layer3_storage.m02_vector_index.ports import (
    ArtifactItem,
    ChunkContentRow,
    HitMetadata,
    PageCommitResult,
    PageContent,
    StoredProfile,
)

from .models import (
    ARTIFACT_ITEMS,
    ARTIFACT_VERSIONS,
    CHUNK_VERSIONS,
    CURRENT_PROJECTIONS,
    DENSE_VECTORS,
    EMBEDDING_PROFILES,
    LEXICAL_TERM_WEIGHTS,
    LEXICAL_VECTORS,
    MANIFEST_ARTIFACTS,
    MANIFEST_BINDINGS,
    MEMBERSHIPS,
    PAGE_RECEIPTS,
    VOCABULARY_TERMS,
)

_BATCH = 500


def aware(value: datetime | None) -> datetime | None:
    """Stored timestamps are UTC; dialects without time zones return naive values."""
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=UTC)


def aware_required(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def vector_item_id(profile_root: str, chunk_id: str) -> str:
    """Membership identity of one vector row: the profile root pins the vector space."""
    return f"{profile_root}:{chunk_id}"


def _artifact(row: Any) -> VectorArtifactVersion:
    return VectorArtifactVersion(
        ArtifactKey(
            row["organization_id"],
            row["artifact_id"],
            row["artifact_version"],
            row["artifact_checksum"],
        ),
        row["group_kind"],
        row["producer_module"],
        row["expected_item_count"],
        row["collection_root"],
        row["profile_root"],
        ArtifactState(row["state"]),
        row["verified_item_count"],
        row["verified_root"],
        row["failure_code"],
    )


def _profile(row: Any) -> StoredProfile:
    dense = lexical = None
    if row["kind"] == "DENSE":
        dense = DenseProfile(row["profile_root"], row["dimension"])
    else:
        lexical = LexicalProfile(
            row["profile_root"],
            row["analyzer_root"],
            row["vocabulary_root"],
            row["corpus_constants_root"],
            float(row["k1"]),
            float(row["b"]),
            int(row["document_count"]),
            float(row["average_length"]),
            int(row["dimension"]),
        )
    return StoredProfile(
        row["organization_id"],
        row["profile_root"],
        row["profile_id"],
        row["kind"],
        row["profile_checksum"],
        row["tokenizer_root"],
        row["preprocessing_root"],
        row["masking_root"],
        dense,
        lexical,
        row["model_id"],
        row["model_revision"],
        row["execution_kind"],
    )


def _receipt(row: Any) -> PageReceipt:
    return PageReceipt(
        PageKey(
            row["organization_id"],
            row["manifest_id"],
            row["manifest_version"],
            row["group_kind"],
            row["artifact_id"],
            row["artifact_version"],
            row["page_key"],
        ),
        row["page_number"],
        row["owner_page_checksum"],
        row["item_count"],
        row["item_root"],
        row["inserted_count"],
        row["unchanged_count"],
        row["reference_receipt_id"],
        row["reference_receipt_checksum"],
        row["idempotency_key_hash"],
        aware_required(row["committed_at"]),
        row["correlation_id"],
    )


def projection_from_row(row: Any) -> CurrentScopeProjection:
    return CurrentScopeProjection(
        row["organization_id"],
        row["scope_key"],
        row["manifest_id"],
        row["manifest_version"],
        row["manifest_checksum"],
        row["receipt_id"],
        row["receipt_checksum"],
        int(row["projection_version"]),
        aware_required(row["activated_at"]),
        row["correlation_id"],
        aware(row["revoked_at"]),
    )


def manifest_from_row(row: Any) -> ManifestBinding:
    return ManifestBinding(
        row["organization_id"],
        row["scope_key"],
        row["manifest_id"],
        row["manifest_version"],
        row["manifest_checksum"],
        aware_required(row["registered_at"]),
        row["correlation_id"],
    )


class SqlVectorRepository:
    """Write, reconciliation and read-projection repository over ``layer3_vector`` only."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # -- reads --------------------------------------------------------------------
    def get_page(self, key: PageKey) -> PageReceipt | None:
        row = (
            self._session.execute(
                select(PAGE_RECEIPTS).where(
                    PAGE_RECEIPTS.c.organization_id == key.organization_id,
                    PAGE_RECEIPTS.c.manifest_id == key.manifest_id,
                    PAGE_RECEIPTS.c.manifest_version == key.manifest_version,
                    PAGE_RECEIPTS.c.group_kind == key.group_kind,
                    PAGE_RECEIPTS.c.artifact_id == key.artifact_id,
                    PAGE_RECEIPTS.c.artifact_version == key.artifact_version,
                    PAGE_RECEIPTS.c.page_key == key.page_key,
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else _receipt(row)

    def get_artifact(
        self, organization_id: str, artifact_id: str, artifact_version: int
    ) -> VectorArtifactVersion | None:
        row = (
            self._session.execute(
                select(ARTIFACT_VERSIONS).where(
                    ARTIFACT_VERSIONS.c.organization_id == organization_id,
                    ARTIFACT_VERSIONS.c.artifact_id == artifact_id,
                    ARTIFACT_VERSIONS.c.artifact_version == artifact_version,
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else _artifact(row)

    def get_profile(self, organization_id: str, profile_root: str) -> StoredProfile | None:
        row = (
            self._session.execute(
                select(EMBEDDING_PROFILES).where(
                    EMBEDDING_PROFILES.c.organization_id == organization_id,
                    EMBEDDING_PROFILES.c.profile_root == profile_root,
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else _profile(row)

    def existing_chunks(
        self, organization_id: str, keys: tuple[ChunkKey, ...]
    ) -> frozenset[ChunkKey]:
        found: set[ChunkKey] = set()
        unique = tuple(dict.fromkeys((key.chunk_id, key.chunk_version) for key in keys))
        for start in range(0, len(unique), _BATCH):
            rows = self._session.execute(
                select(CHUNK_VERSIONS.c.chunk_id, CHUNK_VERSIONS.c.chunk_version).where(
                    CHUNK_VERSIONS.c.organization_id == organization_id,
                    tuple_(CHUNK_VERSIONS.c.chunk_id, CHUNK_VERSIONS.c.chunk_version).in_(
                        unique[start : start + _BATCH]
                    ),
                )
            ).all()
            found.update(ChunkKey(organization_id, row[0], row[1]) for row in rows)
        return frozenset(found)

    def list_page_receipts(self, key: ArtifactKey) -> tuple[PageReceipt, ...]:
        rows = (
            self._session.execute(
                select(PAGE_RECEIPTS)
                .where(
                    PAGE_RECEIPTS.c.organization_id == key.organization_id,
                    PAGE_RECEIPTS.c.artifact_id == key.artifact_id,
                    PAGE_RECEIPTS.c.artifact_version == key.artifact_version,
                )
                .order_by(PAGE_RECEIPTS.c.committed_at, PAGE_RECEIPTS.c.row_id)
            )
            .mappings()
            .all()
        )
        return tuple(_receipt(row) for row in rows)

    def list_artifact_items(self, key: ArtifactKey) -> tuple[ArtifactItem, ...]:
        rows = self._session.execute(
            select(
                ARTIFACT_ITEMS.c.item_kind,
                ARTIFACT_ITEMS.c.item_id,
                ARTIFACT_ITEMS.c.item_version,
                ARTIFACT_ITEMS.c.ordinal,
                ARTIFACT_ITEMS.c.owner_checksum,
            )
            .where(
                ARTIFACT_ITEMS.c.organization_id == key.organization_id,
                ARTIFACT_ITEMS.c.artifact_id == key.artifact_id,
                ARTIFACT_ITEMS.c.artifact_version == key.artifact_version,
            )
            .order_by(ARTIFACT_ITEMS.c.ordinal, ARTIFACT_ITEMS.c.item_id)
        ).all()
        return tuple(ArtifactItem(row[0], row[1], row[2], row[3], row[4]) for row in rows)

    # -- writes -------------------------------------------------------------------
    def _existing(
        self, table: Any, key_columns: tuple[str, ...], org: str, keys: list[tuple[Any, ...]]
    ) -> dict[tuple[Any, ...], Any]:
        found: dict[tuple[Any, ...], Any] = {}
        unique = list(dict.fromkeys(keys))
        for start in range(0, len(unique), _BATCH):
            columns = tuple(table.c[name] for name in key_columns)
            rows = (
                self._session.execute(
                    select(table).where(
                        table.c.organization_id == org,
                        tuple_(*columns).in_(unique[start : start + _BATCH]),
                    )
                )
                .mappings()
                .all()
            )
            found.update({tuple(row[name] for name in key_columns): row for row in rows})
        return found

    def _insert_unique(
        self,
        table: Any,
        key_columns: tuple[str, ...],
        org: str,
        values: list[dict[str, Any]],
        checksum_columns: tuple[str, ...],
    ) -> tuple[list[dict[str, Any]], int]:
        """Insert absent rows; equal rows are unchanged; any differing checksum conflicts."""
        if not values:
            return [], 0
        keys = [tuple(value[name] for name in key_columns) for value in values]
        existing = self._existing(table, key_columns, org, keys)
        fresh: list[dict[str, Any]] = []
        unchanged = 0
        for key, value in zip(keys, values, strict=True):
            prior = existing.get(key)
            if prior is None:
                fresh.append(value)
                existing[key] = value
            elif all(prior[name] == value[name] for name in checksum_columns):
                unchanged += 1
            else:
                raise IntegrityConflict("immutable version already stored with other checksums")
        for start in range(0, len(fresh), _BATCH):
            self._session.execute(insert(table), fresh[start : start + _BATCH])
        return fresh, unchanged

    def commit_page(
        self,
        artifact: VectorArtifactVersion,
        receipt: PageReceipt,
        content: PageContent,
    ) -> PageCommitResult:
        try:
            result = self._commit(artifact, receipt, content)
            self._session.commit()
            return result
        except IntegrityConflict:
            self._session.rollback()
            raise
        except IntegrityError as error:
            # Differing checksums are caught by the read-before-insert comparison above, so a
            # unique violation here is a concurrent writer inserting the same shared row (e.g.
            # the manifest binding of a new manifest). That is retryable: the retry reads the
            # row and compares it. Treating it as a conflict poisoned the artifact forever.
            self._session.rollback()
            raise RetryableStoreError() from error
        except OperationalError as error:
            self._session.rollback()
            raise RetryableStoreError() from error
        except Exception:
            self._session.rollback()
            raise

    def _commit(
        self, artifact: VectorArtifactVersion, receipt: PageReceipt, content: PageContent
    ) -> PageCommitResult:
        org = artifact.key.organization_id
        now = receipt.committed_at
        manifest = content.manifest
        key = artifact.key
        self._insert_unique(
            ARTIFACT_VERSIONS,
            ("artifact_id", "artifact_version"),
            org,
            [
                {
                    "organization_id": org,
                    "artifact_id": key.artifact_id,
                    "artifact_version": key.artifact_version,
                    "artifact_checksum": key.artifact_checksum,
                    "group_kind": artifact.group_kind,
                    "producer_module": artifact.producer_module,
                    "collection_root": artifact.collection_root,
                    "profile_root": artifact.profile_root,
                    "expected_item_count": artifact.expected_item_count,
                    "state": artifact.state.value,
                    "created_at": now,
                }
            ],
            ("artifact_checksum", "collection_root", "expected_item_count", "profile_root"),
        )
        self._insert_unique(
            MANIFEST_BINDINGS,
            ("manifest_id", "manifest_version"),
            org,
            [
                {
                    "organization_id": org,
                    "scope_key": manifest.scope_key,
                    "manifest_id": manifest.manifest_id,
                    "manifest_version": manifest.manifest_version,
                    "manifest_checksum": manifest.manifest_checksum,
                    "registered_at": now,
                    "correlation_id": manifest.correlation_id,
                }
            ],
            ("manifest_checksum", "scope_key"),
        )
        self._insert_unique(
            MANIFEST_ARTIFACTS,
            ("manifest_id", "manifest_version", "artifact_id", "artifact_version"),
            org,
            [
                {
                    "organization_id": org,
                    "manifest_id": manifest.manifest_id,
                    "manifest_version": manifest.manifest_version,
                    "artifact_id": key.artifact_id,
                    "artifact_version": key.artifact_version,
                }
            ],
            (),
        )
        inserted = unchanged = 0
        fresh, same = self._insert_unique(
            CHUNK_VERSIONS,
            ("chunk_id", "chunk_version"),
            org,
            [
                {
                    "organization_id": org,
                    "chunk_id": chunk.key.chunk_id,
                    "chunk_version": chunk.key.chunk_version,
                    "chunk_checksum": chunk.chunk_checksum,
                    "chunk_set_id": chunk.chunk_set_id,
                    "artifact_version": key.artifact_version,
                    "artifact_checksum": key.artifact_checksum,
                    "ordinal": chunk.ordinal,
                    "asset_id": chunk.asset_id,
                    "document_id": chunk.document_id,
                    "document_type": chunk.document_type,
                    "classification": chunk.classification,
                    "text_masked": chunk.text,
                    "text_checksum": chunk.text_checksum,
                    "citation_map_id": chunk.citation.citation_map_id,
                    "citation_map_version": chunk.citation.version,
                    "citation_checksum": chunk.citation.checksum,
                    "citation_map": {
                        "citation_map_id": chunk.citation.citation_map_id,
                        "version": chunk.citation.version,
                        "checksum": chunk.citation.checksum,
                        "rendered_text_checksum": chunk.citation.rendered_text_checksum,
                        "rendered_length_cp": chunk.citation.rendered_length_cp,
                        "segments": [
                            [s.start_cp, s.end_cp_exclusive, s.kind, s.source_reference_id]
                            for s in chunk.citation.segments
                        ],
                    },
                    "evidence_reference_ids": list(chunk.evidence_reference_ids),
                    "source_reference_ids": list(chunk.source_reference_ids),
                    "created_at": now,
                }
                for chunk in content.chunks
            ],
            ("chunk_checksum", "text_checksum", "citation_checksum", "chunk_set_id"),
        )
        inserted, unchanged = inserted + len(fresh), unchanged + same
        if content.profile is not None:
            profile = content.profile
            lexical = profile.lexical
            fresh, same = self._insert_unique(
                EMBEDDING_PROFILES,
                ("profile_root",),
                org,
                [
                    {
                        "organization_id": org,
                        "profile_root": profile.profile_root,
                        "profile_id": profile.profile_id,
                        "kind": profile.kind,
                        "dimension": (
                            profile.dense.dimension if profile.dense else lexical.dimension  # type: ignore[union-attr]
                        ),
                        "model_id": profile.model_id,
                        "model_revision": profile.model_revision,
                        "execution_kind": profile.execution_kind,
                        "tokenizer_root": profile.tokenizer_root,
                        "preprocessing_root": profile.preprocessing_root,
                        "masking_root": profile.masking_root,
                        "analyzer_root": lexical.analyzer_root if lexical else None,
                        "vocabulary_root": lexical.vocabulary_root if lexical else None,
                        "corpus_constants_root": lexical.corpus_constants_root if lexical else None,
                        "k1": lexical.k1 if lexical else None,
                        "b": lexical.b if lexical else None,
                        "document_count": lexical.document_count if lexical else None,
                        "average_length": lexical.average_length if lexical else None,
                        "profile_checksum": profile.profile_checksum,
                        "created_at": now,
                    }
                ],
                ("profile_checksum", "kind"),
            )
            inserted, unchanged = inserted + len(fresh), unchanged + same
        fresh, same = self._insert_unique(
            VOCABULARY_TERMS,
            ("profile_root", "term_id"),
            org,
            [
                {
                    "organization_id": org,
                    "profile_root": term.profile_root,
                    "vocabulary_root": term.vocabulary_root,
                    "term_id": term.term_id,
                    "token": term.token,
                    "document_frequency": term.document_frequency,
                    "term_checksum": term.term_checksum,
                }
                for term in content.vocabulary
            ],
            ("term_checksum", "vocabulary_root"),
        )
        inserted, unchanged = inserted + len(fresh), unchanged + same
        fresh, same = self._insert_unique(
            DENSE_VECTORS,
            ("profile_root", "chunk_id", "chunk_version"),
            org,
            [
                {
                    "organization_id": org,
                    "profile_root": row.profile_root,
                    "chunk_id": row.chunk.chunk_id,
                    "chunk_version": row.chunk.chunk_version,
                    "artifact_id": key.artifact_id,
                    "artifact_version": key.artifact_version,
                    "row_checksum": row.row_checksum,
                    "vector_checksum": row.vector_checksum,
                    "embedding": row.values,
                    "created_at": now,
                }
                for row in content.dense_rows
            ],
            ("vector_checksum",),
        )
        inserted, unchanged = inserted + len(fresh), unchanged + same
        lexical_values = [
            {
                "organization_id": org,
                "profile_root": row.profile_root,
                "vocabulary_root": row.vocabulary_root,
                "chunk_id": row.chunk.chunk_id,
                "chunk_version": row.chunk.chunk_version,
                "artifact_id": key.artifact_id,
                "artifact_version": key.artifact_version,
                "vector_checksum": row.vector_checksum,
                "nonzero_count": row.nonzero_count,
                "created_at": now,
            }
            for row in content.lexical_rows
        ]
        fresh, same = self._insert_unique(
            LEXICAL_VECTORS,
            ("profile_root", "chunk_id", "chunk_version"),
            org,
            lexical_values,
            ("vector_checksum", "vocabulary_root"),
        )
        inserted, unchanged = inserted + len(fresh), unchanged + same
        new_vectors = {(value["chunk_id"], value["chunk_version"]) for value in fresh}
        weights = [
            {
                "organization_id": org,
                "profile_root": row.profile_root,
                "chunk_id": row.chunk.chunk_id,
                "chunk_version": row.chunk.chunk_version,
                "term_id": term,
                "weight": weight,
                "pair_ordinal": position,
            }
            for row in content.lexical_rows
            if (row.chunk.chunk_id, row.chunk.chunk_version) in new_vectors
            for position, (term, weight) in enumerate(row.pairs)
        ]
        for start in range(0, len(weights), 2_000):
            self._session.execute(insert(LEXICAL_TERM_WEIGHTS), weights[start : start + 2_000])
        self._insert_unique(
            ARTIFACT_ITEMS,
            ("artifact_id", "artifact_version", "item_kind", "item_id", "item_version"),
            org,
            [
                {
                    "organization_id": org,
                    "artifact_id": key.artifact_id,
                    "artifact_version": key.artifact_version,
                    "item_kind": item.item_kind,
                    "item_id": item.item_id,
                    "item_version": item.item_version,
                    "ordinal": item.ordinal,
                    "owner_checksum": item.owner_checksum,
                }
                for item in content.items
            ],
            ("ordinal", "owner_checksum"),
        )
        self._insert_unique(
            MEMBERSHIPS,
            ("manifest_id", "manifest_version", "item_kind", "item_id", "item_version"),
            org,
            list(self._memberships(org, manifest, key, content)),
            ("artifact_id", "artifact_version"),
        )
        self._session.execute(
            insert(PAGE_RECEIPTS).values(
                organization_id=org,
                manifest_id=receipt.key.manifest_id,
                manifest_version=receipt.key.manifest_version,
                group_kind=receipt.key.group_kind,
                artifact_id=receipt.key.artifact_id,
                artifact_version=receipt.key.artifact_version,
                page_key=receipt.key.page_key,
                page_number=receipt.page_number,
                owner_page_checksum=receipt.owner_page_checksum,
                item_count=receipt.item_count,
                item_root=receipt.item_root,
                inserted_count=inserted,
                unchanged_count=unchanged,
                reference_receipt_id=receipt.reference_receipt_id,
                reference_receipt_checksum=receipt.reference_receipt_checksum,
                idempotency_key_hash=receipt.idempotency_key_hash,
                committed_at=receipt.committed_at,
                correlation_id=receipt.correlation_id,
            )
        )
        return PageCommitResult(inserted, unchanged)

    @staticmethod
    def _memberships(
        org: str, manifest: ManifestBinding, key: ArtifactKey, content: PageContent
    ) -> Iterable[dict[str, Any]]:
        base = {
            "organization_id": org,
            "manifest_id": manifest.manifest_id,
            "manifest_version": manifest.manifest_version,
            "artifact_id": key.artifact_id,
            "artifact_version": key.artifact_version,
            "state": MembershipState.MATERIALIZED.value,
        }
        for chunk in content.chunks:
            yield {
                **base,
                "item_kind": "CHUNK",
                "item_id": chunk.key.chunk_id,
                "item_version": chunk.key.chunk_version,
            }
        for row in content.dense_rows:
            yield {
                **base,
                "item_kind": "DENSE",
                "item_id": vector_item_id(row.profile_root, row.chunk.chunk_id),
                "item_version": row.chunk.chunk_version,
            }
        for vector in content.lexical_rows:
            yield {
                **base,
                "item_kind": "LEXICAL",
                "item_id": vector_item_id(vector.profile_root, vector.chunk.chunk_id),
                "item_version": vector.chunk.chunk_version,
            }

    def record_artifact_failure(
        self, artifact: VectorArtifactVersion, manifest: ManifestBinding
    ) -> None:
        """Persist FAILED_INTEGRITY and bind it to the manifest so it can never verify."""
        self._session.rollback()
        org = artifact.key.organization_id
        if self.get_manifest(org, manifest.manifest_id, manifest.manifest_version) is None:
            self._session.execute(
                insert(MANIFEST_BINDINGS).values(
                    organization_id=org,
                    scope_key=manifest.scope_key,
                    manifest_id=manifest.manifest_id,
                    manifest_version=manifest.manifest_version,
                    manifest_checksum=manifest.manifest_checksum,
                    registered_at=manifest.registered_at,
                    correlation_id=manifest.correlation_id,
                )
            )
        bound = self._session.execute(
            select(MANIFEST_ARTIFACTS.c.row_id).where(
                MANIFEST_ARTIFACTS.c.organization_id == org,
                MANIFEST_ARTIFACTS.c.manifest_id == manifest.manifest_id,
                MANIFEST_ARTIFACTS.c.manifest_version == manifest.manifest_version,
                MANIFEST_ARTIFACTS.c.artifact_id == artifact.key.artifact_id,
                MANIFEST_ARTIFACTS.c.artifact_version == artifact.key.artifact_version,
            )
        ).first()
        if bound is None:
            self._session.execute(
                insert(MANIFEST_ARTIFACTS).values(
                    organization_id=org,
                    manifest_id=manifest.manifest_id,
                    manifest_version=manifest.manifest_version,
                    artifact_id=artifact.key.artifact_id,
                    artifact_version=artifact.key.artifact_version,
                )
            )
        if self.get_artifact(*artifact.key.stable) is None:
            self._session.execute(
                insert(ARTIFACT_VERSIONS).values(
                    organization_id=artifact.key.organization_id,
                    artifact_id=artifact.key.artifact_id,
                    artifact_version=artifact.key.artifact_version,
                    artifact_checksum=artifact.key.artifact_checksum,
                    group_kind=artifact.group_kind,
                    producer_module=artifact.producer_module,
                    collection_root=artifact.collection_root,
                    profile_root=artifact.profile_root,
                    expected_item_count=artifact.expected_item_count,
                    state=artifact.state.value,
                    failure_code=artifact.failure_code,
                    created_at=_now_from(self._session),
                )
            )
            self._session.commit()
            return
        self.save_artifact_state(artifact)

    def save_artifact_state(self, artifact: VectorArtifactVersion) -> None:
        values: dict[str, Any] = {
            "state": artifact.state.value,
            "verified_item_count": artifact.verified_item_count,
            "verified_root": artifact.verified_root,
            "failure_code": artifact.failure_code,
        }
        if artifact.state is ArtifactState.VERIFIED:
            values["verified_at"] = _now_from(self._session)
        self._session.execute(
            update(ARTIFACT_VERSIONS)
            .where(
                ARTIFACT_VERSIONS.c.organization_id == artifact.key.organization_id,
                ARTIFACT_VERSIONS.c.artifact_id == artifact.key.artifact_id,
                ARTIFACT_VERSIONS.c.artifact_version == artifact.key.artifact_version,
                ARTIFACT_VERSIONS.c.state == ArtifactState.MATERIALIZING.value,
            )
            .values(**values)
        )
        self._session.commit()

    # -- search read projection ------------------------------------------------------
    def get_projection(self, organization_id: str, scope_key: str) -> CurrentScopeProjection | None:
        row = (
            self._session.execute(
                select(CURRENT_PROJECTIONS).where(
                    CURRENT_PROJECTIONS.c.organization_id == organization_id,
                    CURRENT_PROJECTIONS.c.scope_key == scope_key,
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else projection_from_row(row)

    def get_manifest(
        self, organization_id: str, manifest_id: str, manifest_version: int
    ) -> ManifestBinding | None:
        row = (
            self._session.execute(
                select(MANIFEST_BINDINGS).where(
                    MANIFEST_BINDINGS.c.organization_id == organization_id,
                    MANIFEST_BINDINGS.c.manifest_id == manifest_id,
                    MANIFEST_BINDINGS.c.manifest_version == manifest_version,
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else manifest_from_row(row)

    def serving_profiles(
        self,
        organization_id: str,
        manifest_id: str,
        manifest_version: int,
        membership_states: tuple[str, ...],
    ) -> tuple[tuple[StoredProfile, int], ...]:
        """Profiles with vectors that are visible members of one manifest, with their counts."""
        root = func.substr(MEMBERSHIPS.c.item_id, 1, 64)
        rows = self._session.execute(
            select(MEMBERSHIPS.c.item_kind, root.label("profile_root"), func.count())
            .where(
                MEMBERSHIPS.c.organization_id == organization_id,
                MEMBERSHIPS.c.manifest_id == manifest_id,
                MEMBERSHIPS.c.manifest_version == manifest_version,
                MEMBERSHIPS.c.item_kind.in_(("LEXICAL", "DENSE")),
                MEMBERSHIPS.c.state.in_(membership_states),
            )
            .group_by(MEMBERSHIPS.c.item_kind, root)
            .order_by(MEMBERSHIPS.c.item_kind, root)
        ).all()
        found: list[tuple[StoredProfile, int]] = []
        for kind, profile_root, count in rows:
            profile = self.get_profile(organization_id, str(profile_root))
            if profile is None or profile.kind != kind:
                raise IntegrityConflict("vector membership names an unknown profile")
            found.append((profile, int(count)))
        return tuple(found)

    def load_hit_metadata(
        self,
        organization_id: str,
        manifest_id: str,
        manifest_version: int,
        keys: tuple[ChunkKey, ...],
    ) -> dict[ChunkKey, HitMetadata]:
        if not keys:
            return {}
        chunk = CHUNK_VERSIONS
        member = MEMBERSHIPS
        rows = (
            self._session.execute(
                select(chunk, member.c.state)
                .join(
                    member,
                    and_(
                        member.c.organization_id == chunk.c.organization_id,
                        member.c.item_kind == "CHUNK",
                        member.c.item_id == chunk.c.chunk_id,
                        member.c.item_version == chunk.c.chunk_version,
                        member.c.manifest_id == manifest_id,
                        member.c.manifest_version == manifest_version,
                    ),
                )
                .where(
                    chunk.c.organization_id == organization_id,
                    tuple_(chunk.c.chunk_id, chunk.c.chunk_version).in_(
                        [(key.chunk_id, key.chunk_version) for key in keys]
                    ),
                )
            )
            .mappings()
            .all()
        )
        return {
            ChunkKey(organization_id, row["chunk_id"], row["chunk_version"]): HitMetadata(
                row["chunk_id"],
                row["chunk_version"],
                row["chunk_set_id"],
                row["artifact_version"],
                row["artifact_checksum"],
                row["classification"],
                row["asset_id"],
                row["document_id"],
                row["document_type"],
                row["citation_map_id"],
                row["citation_map_version"],
                row["citation_checksum"],
                tuple(row["evidence_reference_ids"]),
                row["state"],
            )
            for row in rows
        }

    def load_chunk_content(
        self,
        organization_id: str,
        manifest_id: str,
        manifest_version: int,
        membership_states: tuple[str, ...],
        keys: tuple[ChunkKey, ...],
    ) -> dict[ChunkKey, ChunkContentRow]:
        """Text and citation map of the requested chunks that are visible manifest members."""
        if not keys:
            return {}
        chunk = CHUNK_VERSIONS
        member = MEMBERSHIPS
        rows = (
            self._session.execute(
                select(chunk)
                .join(
                    member,
                    and_(
                        member.c.organization_id == chunk.c.organization_id,
                        member.c.item_kind == "CHUNK",
                        member.c.item_id == chunk.c.chunk_id,
                        member.c.item_version == chunk.c.chunk_version,
                        member.c.manifest_id == manifest_id,
                        member.c.manifest_version == manifest_version,
                        member.c.state.in_(membership_states),
                    ),
                )
                .where(
                    chunk.c.organization_id == organization_id,
                    tuple_(chunk.c.chunk_id, chunk.c.chunk_version).in_(
                        [(key.chunk_id, key.chunk_version) for key in keys]
                    ),
                )
            )
            .mappings()
            .all()
        )
        return {
            ChunkKey(organization_id, row["chunk_id"], row["chunk_version"]): ChunkContentRow(
                row["chunk_id"],
                row["chunk_version"],
                row["chunk_set_id"],
                row["artifact_version"],
                row["classification"],
                row["asset_id"],
                row["document_id"],
                row["document_type"],
                row["text_masked"],
                row["text_checksum"],
                row["citation_map_id"],
                row["citation_map_version"],
                row["citation_checksum"],
                dict(row["citation_map"]),
            )
            for row in rows
        }


def _now_from(_: Session) -> datetime:
    return datetime.now(UTC)


__all__ = ["SqlVectorRepository", "manifest_from_row", "projection_from_row", "vector_item_id"]
