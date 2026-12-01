"""Composition-level adapter: exact producer outputs of one run -> M08 inputs.

M08 owns no reader of another module.  This adapter (outside every module, like
``runtime_executors``) reads only public readers and runtimes:

* M01 run, snapshot and steps (the step outputs are the exact references);
* M04 ``ChunkingInputPageV2`` for documents (element text = the evidence
  identity cited) and the V1 normalized-page reader for record collections;
* M05 V2 batch reader (objects, member lineage, open review targets) and exact
  look-ups of cited objects produced outside the run (cross-source links);
* M06 ``SemanticBatchReader`` (view ALL, artifact bodies and payloads in bulk);
* M07 result read model (chunk sets, chunks, current pointers, embedding sets,
  stored vectors) in bulk - documents only.

A run is judged per unit: each document (reader M03) and each record
collection (reader M02).  It never writes.  Reads report a reason instead of
raising, so a broken producer output becomes a failed rule, not a crash.
"""

from __future__ import annotations

import base64
import struct
import time
from collections.abc import Callable
from functools import partial
from typing import Any, cast
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v1.run_outputs import (
    QUALITY_NODE_KEY,
    quality_predecessors,
    run_output_set,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchReadRequestV1,
    NormalizedRecordV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2.reader import (
    ChunkingInputReadRequestV2,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    EntityResolutionBatchReadRequestV2,
    ExactEntityLookupRequestV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1.batches import (
    SemanticBatchReadRequestV1,
)
from data_platform.layer2_processing.m08_quality_review.public.v1.run_quality import (
    ChunkLineV1,
    ChunkSetViewV1,
    ChunkViewV1,
    DocumentInputV1,
    EmbeddingSetViewV1,
    EntityViewV1,
    EvidenceRefV1,
    NormalizedViewV1,
    OutputRefV1,
    QualityRunCommandV1,
    RecordSetViewV1,
    RecordViewV1,
    RunQualityInputV1,
    SemanticItemV1,
    SemanticViewV1,
    UnitKind,
)

_PAGE = 500
_LOOKUP_KIND = {
    "ENTITY_SNAPSHOT": "ENTITY_SNAPSHOT",
    "ENTITY_MEMBER": "MEMBER",
    "ENTITY_RELATION": "RELATION",
}
_DONE = frozenset({"SUCCEEDED", "SKIPPED"})
_READERS: dict[str, UnitKind] = {"L2-M03": "DOCUMENT", "L2-M02": "RECORDS"}


def _error(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {str(exc)[:160]}"


def _retry[T](call: Callable[..., T], *args: Any, attempts: int = 3, delay: float = 1.0) -> T:
    """Retry a read on transient database/network errors (reads are idempotent)."""
    for attempt in range(1, attempts + 1):
        try:
            return call(*args)
        except (ValueError, PermissionError, KeyError):
            raise  # a binding/contract failure is not transient
        except Exception:
            if attempt == attempts:
                raise
            time.sleep(delay * attempt)
    raise AssertionError("unreachable")  # pragma: no cover


Report = Callable[[str, int | None, int | None], None]


def _no_report(_phase: str, _done: int | None = None, _total: int | None = None) -> None:
    return None


def decode_float32(payload: str) -> tuple[float, ...]:
    raw = base64.b64decode(payload)
    return struct.unpack(f"<{len(raw) // 4}f", raw)


def plain_value(value: Any) -> Any:
    """A normalized M04 value as plain JSON (scalars, lists, objects)."""
    kind = str(getattr(value, "kind", ""))
    kind = kind.rsplit(".", 1)[-1]
    if kind == "ARRAY":
        return [plain_value(item) for item in getattr(value, "items", None) or ()]
    if kind == "OBJECT":
        return {key: plain_value(item) for key, item in getattr(value, "entries", None) or ()}
    return getattr(value, "value", None)


def _ref(reference: Any, role: str) -> EvidenceRefV1 | None:
    if reference is None:
        return None
    return EvidenceRefV1(
        owner=str(reference.owner),
        kind=str(reference.kind),
        object_id=str(reference.object_id),
        checksum=str(reference.checksum),
        support_role=role,
    )


def _processors(payload_value: Any, reason_codes: tuple[str, ...]) -> tuple[str, ...]:
    if isinstance(payload_value, dict) and isinstance(payload_value.get("processors"), list):
        found = tuple(str(item) for item in payload_value["processors"] if item)
        if found:
            return found
    if any("MODEL" in code for code in reason_codes):
        return ("MODEL",)
    return ("RULE",)


class QualityRunInputReader:
    def __init__(
        self,
        *,
        read_run: Callable[[str, UUID], tuple[Any, Any, tuple[Any, ...]]],
        read_chunking_page: Callable[[ChunkingInputReadRequestV2], Any],
        entity_reader: Any,
        semantic_reader: Any,
        chunking_results: Any,
        read_normalized_page: Callable[[NormalizationBatchReadRequestV1], Any] | None = None,
        asset_names: Callable[[Any], dict[str, str]] | None = None,
        lookup_limit: int = 5_000,
    ) -> None:
        self._read_run = read_run
        self._read_chunking_page = read_chunking_page
        self._read_normalized_page = read_normalized_page
        self._entities = entity_reader
        self._semantics = semantic_reader
        self._chunks = chunking_results
        self._asset_names = asset_names
        self._lookup_limit = lookup_limit

    def __call__(
        self,
        command: QualityRunCommandV1,
        *,
        heartbeat: Callable[[], None] | None = None,
        progress: Report | None = None,
    ) -> RunQualityInputV1:
        beat = heartbeat or (lambda: None)
        report: Report = progress or _no_report
        organization_id = command.organization_id
        run, snapshot, steps = self._read_run(organization_id, command.run_id)
        nodes = {node.node_key: node for node in snapshot.nodes}
        by_key = {step.node_key: step for step in steps}
        predecessors = [
            edge.predecessor for edge in snapshot.edges if edge.successor == QUALITY_NODE_KEY
        ] or quality_predecessors(snapshot.nodes)
        _set_id, derived = run_output_set(
            [
                (
                    key,
                    artifact.artifact_kind,
                    str(artifact.artifact_id),
                    artifact.artifact_version,
                    artifact.checksum_sha256,
                )
                for key in predecessors
                if key in by_key
                for artifact in by_key[key].output_artifacts
            ]
        )
        unfinished = tuple(
            sorted(
                step.node_key
                for step in steps
                if step.node_key != QUALITY_NODE_KEY
                and nodes[step.node_key].activation_mode != "DISABLED"
                and step.state not in _DONE
            )
        )
        kinds: dict[str, UnitKind] = {
            node.asset_id: _READERS[node.target_module]
            for node in snapshot.nodes
            if node.node_key.endswith(":read") and node.target_module in _READERS
        }
        units = sorted(kinds)
        others = sorted(
            {node.asset_id for node in snapshot.nodes if node.asset_id}.difference(units)
        )
        expected: dict[str, list[str]] = {asset: [] for asset in units}
        for node in snapshot.nodes:
            if node.asset_id in expected and node.activation_mode != "DISABLED":
                expected[node.asset_id].append(node.target_module)
        mime = {asset.asset_id: asset.mime_type for asset in snapshot.assets}
        names = self._asset_names(snapshot) if self._asset_names is not None else {}
        outputs: dict[str, list[OutputRefV1]] = {asset: [] for asset in units}
        for key, step in by_key.items():
            node = nodes.get(key)
            if node is None or node.asset_id not in outputs:
                continue
            for artifact in step.output_artifacts:
                outputs[node.asset_id].append(
                    OutputRefV1(
                        node_key=key,
                        module=node.target_module,
                        artifact_kind=artifact.artifact_kind,
                        artifact_id=str(artifact.artifact_id),
                        version=artifact.artifact_version,
                        checksum=artifact.checksum_sha256,
                        state=step.state,
                    )
                )
        chunk_views = self._chunk_sets(
            organization_id, {k: v for k, v in outputs.items() if kinds[k] == "DOCUMENT"}, report
        )
        beat()
        semantic_views = self._semantic_views(organization_id, outputs, beat, report)
        beat()
        entity_views = self._entity_views(organization_id, outputs, semantic_views, beat, report)
        beat()
        result: list[DocumentInputV1] = []
        for position, asset in enumerate(units):
            report("READ_M04", position, len(units))
            refs = tuple(sorted(outputs[asset], key=lambda item: item.module))
            by_module = {item.module: item for item in refs}
            kind = kinds[asset]
            result.append(
                DocumentInputV1(
                    asset_id=asset,
                    display_name=names.get(asset, asset),
                    mime_type=mime.get(asset),
                    outputs=refs,
                    normalized=(
                        self._normalized(organization_id, by_module.get("L2-M04"))
                        if kind == "DOCUMENT"
                        else None
                    ),
                    records=(
                        self._records(organization_id, by_module.get("L2-M04"))
                        if kind == "RECORDS"
                        else None
                    ),
                    entities=entity_views.get(asset),
                    semantics=semantic_views.get(asset),
                    chunks=chunk_views.get(asset),
                    unit_kind=kind,
                    expected_modules=tuple(sorted(set(expected[asset]))),
                )
            )
            beat()
        return RunQualityInputV1(
            organization_id=organization_id,
            run_id=str(run.run_id),
            root_run_id=str(run.root_run_id),
            snapshot_id=str(snapshot.snapshot_id),
            snapshot_checksum=snapshot.checksum,
            policy_id=snapshot.policy_id,
            expected_output_set_checksum=command.output_set_checksum,
            derived_output_set_checksum=derived,
            documents=tuple(result),
            step_effects=tuple(sorted((step.node_key, step.semantic_effect_key) for step in steps)),
            unfinished_steps=unfinished,
            embedding_sets=(
                self._embedding_sets(organization_id)
                if any(kind == "DOCUMENT" for kind in kinds.values())
                else ()
            ),
            other_assets=tuple(others),
        )

    # -- M04 -------------------------------------------------------------------------
    def _normalized(self, organization_id: str, ref: OutputRefV1 | None) -> NormalizedViewV1 | None:
        if ref is None:
            return None
        elements: dict[str, str] = {}
        output_ids: dict[str, str] = {}
        cursor: str | None = None
        try:
            while True:
                page = _retry(
                    self._read_chunking_page,
                    ChunkingInputReadRequestV2(
                        organization_id=organization_id,
                        batch_id=UUID(ref.artifact_id),
                        batch_version=ref.version,
                        root_checksum=ref.checksum,
                        cursor=cursor,
                        page_size=_PAGE,
                    ),
                )
                if page.root_checksum != ref.checksum:
                    raise ValueError("M04 page root mismatch")
                for element in page.elements:
                    elements[str(element.element_id)] = element.normalized_text or ""
                    output_ref = getattr(element, "normalized_output_ref", None)
                    if output_ref is not None:
                        output_ids[str(output_ref.object_id)] = str(output_ref.checksum)
                cursor = page.next_cursor
                if cursor is None:
                    break
        except Exception as exc:  # a producer read failure becomes a rule failure
            return NormalizedViewV1(ref.artifact_id, ref.checksum, False, _error(exc))
        return NormalizedViewV1(ref.artifact_id, ref.checksum, True, None, elements, output_ids)

    def _records(self, organization_id: str, ref: OutputRefV1 | None) -> RecordSetViewV1 | None:
        if ref is None:
            return None
        if self._read_normalized_page is None:
            return RecordSetViewV1(
                ref.artifact_id, ref.checksum, False, "M04_RECORD_READER_MISSING"
            )
        records: dict[str, RecordViewV1] = {}
        cursor: str | None = None
        try:
            while True:
                page = _retry(
                    self._read_normalized_page,
                    NormalizationBatchReadRequestV1(
                        organization_id=organization_id,
                        consumer_module="L2-M08",
                        batch_id=UUID(ref.artifact_id),
                        root_checksum=ref.checksum,
                        cursor=cursor,
                        page_size=_PAGE,
                    ),
                )
                if page.root_checksum != ref.checksum:
                    raise ValueError("M04 page root mismatch")
                for output in page.outputs:
                    if not isinstance(output, NormalizedRecordV1):
                        continue
                    values: dict[str, Any] = {}
                    for item in output.fields:
                        if item.value is None:
                            continue
                        value = plain_value(item.value)
                        if value is None or isinstance(value, (str, int, float, bool)):
                            values[item.canonical_path] = value
                    records[output.output_id] = RecordViewV1(
                        output_id=output.output_id,
                        checksum=output.output_checksum,
                        rejected=output.rejected,
                        completeness=str(
                            getattr(output.completeness, "value", output.completeness)
                        ),
                        review_reasons=len(output.review_reasons),
                        values=values,
                    )
                cursor = page.next_cursor
                if cursor is None:
                    break
        except Exception as exc:
            return RecordSetViewV1(ref.artifact_id, ref.checksum, False, _error(exc))
        return RecordSetViewV1(ref.artifact_id, ref.checksum, True, None, records)

    # -- M05 -------------------------------------------------------------------------
    def _entity_views(
        self,
        organization_id: str,
        outputs: dict[str, list[OutputRefV1]],
        semantics: dict[str, SemanticViewV1],
        beat: Callable[[], None],
        report: Report = _no_report,
    ) -> dict[str, EntityViewV1]:
        views: dict[str, EntityViewV1] = {}
        batches: dict[str, tuple[OutputRefV1, Any, dict[str, str], dict[str, str], set[str]]] = {}
        for position, (asset, refs) in enumerate(outputs.items()):
            report("READ_M05", position, len(outputs))
            ref = next((item for item in refs if item.module == "L2-M05"), None)
            if ref is None:
                continue
            objects: dict[str, str] = {}
            member_outputs: dict[str, str] = {}
            review_targets: set[str] = set()
            try:
                request = EntityResolutionBatchReadRequestV2(
                    organization_id=organization_id,
                    consumer_module="L2-M08",
                    batch_id=UUID(ref.artifact_id),
                    batch_version=ref.version,
                    root_checksum=ref.checksum,
                    page_size=_PAGE,
                )
                batch = _retry(self._entities.resolve, request)
                cursor: str | None = None
                while True:
                    page = _retry(
                        self._entities.read_page, request.model_copy(update={"cursor": cursor})
                    )
                    for member in page.members:
                        objects[member.member_version_id] = member.member_checksum
                        output = member.normalized_output
                        # Record members usually bind a NORMALIZED_OUTPUT_SLICE (a
                        # derived slice id one record can yield several of); only
                        # exact output references are comparable with M04.
                        if str(output.kind) == "NORMALIZED_OUTPUT":
                            member_outputs[str(output.object_id)] = str(output.checksum)
                    for snapshot in page.snapshots:
                        objects[snapshot.entity_id] = snapshot.snapshot_checksum
                    for relation in page.relations:
                        objects[relation.relation_id] = relation.relation_checksum
                    for requirement in getattr(page, "review_requirements", ()) or ():
                        review_targets.add(str(requirement.target.object_id))
                    cursor = page.next_cursor
                    if cursor is None:
                        break
            except Exception as exc:
                views[asset] = EntityViewV1(ref.artifact_id, ref.checksum, False, _error(exc))
                continue
            batches[asset] = (ref, batch, objects, member_outputs, review_targets)
            beat()
        # Evidence and subjects may cite objects produced outside this run (a
        # PDF mention linked to a Mongo customer): resolve each such object
        # exactly once (bounded), never by name.
        own: dict[str, str] = {}
        for _ref, _batch, objects, _members, _targets in batches.values():
            own.update(objects)
        resolved: dict[tuple[str, str], bool] = {}
        lookups = 0
        for asset, (ref, batch, objects, member_outputs, review_targets) in batches.items():
            batch_ids = frozenset(objects)
            external: set[str] = set()
            view = semantics.get(asset)
            for item in () if view is None else view.items:
                for cited in (*item.evidence, *item.subjects):
                    kind = _LOOKUP_KIND.get(cited.kind)
                    if cited.owner != "L2-M05" or kind is None:
                        continue
                    if own.get(cited.object_id) == cited.checksum:
                        objects.setdefault(cited.object_id, cited.checksum)
                        continue
                    key = (cited.object_id, cited.checksum)
                    if key not in resolved:
                        if lookups >= self._lookup_limit:
                            continue
                        lookups += 1
                        try:
                            self._entities.lookup_exact(
                                ExactEntityLookupRequestV2(
                                    organization_id=organization_id,
                                    batch_id=UUID(ref.artifact_id),
                                    batch_version=ref.version,
                                    root_checksum=ref.checksum,
                                    object_kind=cast(Any, kind),
                                    object_id=cited.object_id,
                                    object_checksum=cited.checksum,
                                )
                            )
                            resolved[key] = True
                        except Exception:  # unresolved stays absent (the rule fails)
                            resolved[key] = False
                    if resolved[key]:
                        objects[cited.object_id] = cited.checksum
                        if cited.object_id not in own:
                            external.add(cited.object_id)
            views[asset] = EntityViewV1(
                ref.artifact_id,
                ref.checksum,
                True,
                None,
                member_count=batch.member_count,
                snapshot_count=batch.snapshot_count,
                relation_count=batch.relation_count,
                review_requirement_count=batch.review_requirement_count,
                objects=objects,
                external_ids=frozenset(external),
                batch_ids=batch_ids,
                member_outputs=member_outputs,
                review_target_ids=frozenset(review_targets),
            )
        return views

    # -- M06 -------------------------------------------------------------------------
    def _semantic_views(
        self,
        organization_id: str,
        outputs: dict[str, list[OutputRefV1]],
        beat: Callable[[], None],
        report: Report = _no_report,
    ) -> dict[str, SemanticViewV1]:
        views: dict[str, SemanticViewV1] = {}
        pending: dict[str, tuple[OutputRefV1, Any, list[Any]]] = {}
        for position, (asset, refs) in enumerate(outputs.items()):
            report("READ_M06", position, len(outputs))
            ref = next((item for item in refs if item.module == "L2-M06"), None)
            if ref is None:
                continue
            try:
                request = SemanticBatchReadRequestV1(
                    organization_id=organization_id,
                    consumer_module="L2-M08",
                    batch_id=ref.artifact_id,
                    batch_version=ref.version,
                    collection_root=ref.checksum,
                    view="ALL",
                    page_size=_PAGE,
                )
                batch = _retry(self._semantics.resolve, request)
                items: list[Any] = []
                number: int | None = 1
                while number is not None:
                    page = _retry(
                        self._semantics.read_page,
                        request.model_copy(update={"page_number": number}),
                    )
                    items.extend(page.items)
                    number = page.next_page_number
                pending[asset] = (ref, batch, items)
            except Exception as exc:
                views[asset] = SemanticViewV1(ref.artifact_id, ref.checksum, False, _error(exc))
        beat()
        references = [item for _ref, _batch, items in pending.values() for item in items]
        bodies: dict[str, Any] = {}
        payloads: dict[str, Any] = {}
        try:
            for start in range(0, len(references), 2_000):
                chunk = references[start : start + 2_000]
                for response in _retry(self._semantics.read_artifacts, organization_id, chunk):
                    bodies[response.reference.artifact_id] = response.artifact
                beat()
                report("READ_M06_BODIES", start + len(chunk), len(references))
            checksums = sorted(
                {
                    str(body.payload.payload_checksum)
                    for body in bodies.values()
                    if getattr(body, "payload", None) is not None
                }
            )
            read_payloads = getattr(self._semantics, "read_payloads", None)
            if read_payloads is not None:
                for start in range(0, len(checksums), 2_000):
                    payloads.update(
                        _retry(read_payloads, organization_id, checksums[start : start + 2_000])
                    )
        except Exception as exc:
            for asset, (ref, _batch, _items) in pending.items():
                views[asset] = SemanticViewV1(ref.artifact_id, ref.checksum, False, _error(exc))
            return views
        for asset, (ref, batch, items) in pending.items():
            views[asset] = SemanticViewV1(
                batch_id=ref.artifact_id,
                collection_root=batch.collection_root,
                resolved=True,
                counts=batch.counts.model_dump(),
                items=tuple(
                    self._semantic_item(item, bodies.get(item.artifact_id), payloads)
                    for item in items
                ),
                run_id=str(batch.run_id),
                step_id=str(batch.step_id),
                input_root=batch.input_root,
            )
        return views

    @staticmethod
    def _semantic_item(item: Any, artifact: Any, payloads: dict[str, Any]) -> SemanticItemV1:
        confidence = getattr(artifact, "confidence", None)
        disposition = getattr(artifact, "disposition", None)
        reason_codes = tuple(getattr(disposition, "reason_codes", ()) or ())
        payload = getattr(artifact, "payload", None)
        payload_value = None if payload is None else payloads.get(str(payload.payload_checksum))
        subjects = tuple(
            ref
            for ref in (
                _ref(getattr(getattr(artifact, "subject", None), "reference", None), "SUBJECT"),
                _ref(
                    getattr(getattr(artifact, "object_subject", None), "reference", None), "OBJECT"
                ),
                _ref(getattr(artifact, "linked_entity", None), "LINKED"),
            )
            if ref is not None
        )
        return SemanticItemV1(
            artifact_id=item.artifact_id,
            logical_id=item.logical_id,
            version=item.version,
            artifact_kind=str(getattr(item.artifact_kind, "value", item.artifact_kind)),
            checksum=item.checksum,
            disposition=item.disposition,
            acceptance_basis=item.acceptance_basis,
            semantic_key=getattr(artifact, "semantic_key", None),
            decision_score_bp=getattr(confidence, "decision_score_bp", None),
            support_coverage_bp=getattr(artifact, "support_coverage_bp", None),
            reason_codes=reason_codes,
            evidence=tuple(
                EvidenceRefV1(
                    owner=binding.evidence.owner,
                    kind=binding.evidence.kind,
                    object_id=binding.evidence.object_id,
                    checksum=binding.evidence.checksum,
                    support_role=binding.support_role,
                )
                for binding in (getattr(artifact, "evidence", ()) or ())
            ),
            subjects=subjects,
            payload_value=payload_value,
            derivation_formula=getattr(artifact, "derivation_formula", None),
            conclusion_code=getattr(artifact, "conclusion_code", None),
            fact_ids=tuple(
                str(ref.object_id) for ref in (getattr(artifact, "fact_refs", ()) or ())
            ),
            processors=_processors(payload_value, reason_codes),
        )

    # -- M07 -------------------------------------------------------------------------
    def _chunk_sets(
        self,
        organization_id: str,
        outputs: dict[str, list[OutputRefV1]],
        report: Report = _no_report,
    ) -> dict[str, ChunkSetViewV1]:
        refs = {
            asset: ref
            for asset, items in outputs.items()
            for ref in items
            if ref.module == "L2-M07"
        }
        if not refs:
            return {}
        set_ids = sorted({ref.artifact_id for ref in refs.values()})
        try:
            sets = _retry(self._chunks.chunk_sets, organization_id, set_ids)
            pointers = _retry(self._chunks.current_documents, organization_id)
            chunk_ids = [
                chunk_id for value in sets.values() for chunk_id in value.get("chunk_ids", ())
            ]
            chunks: dict[str, Any] = {}
            for start in range(0, len(chunk_ids), 1_000):
                report("READ_M07", start, len(chunk_ids) + 1_000)
                part = chunk_ids[start : start + 1_000]
                chunks.update(
                    _retry(partial(self._chunks.chunks, full=True), organization_id, part)
                )
            report("READ_M07", len(chunk_ids), len(chunk_ids) + 1_000)
            vectors = _retry(self._chunks.vectors, organization_id, set_ids)
        except Exception as exc:
            return {
                asset: ChunkSetViewV1(ref.artifact_id, ref.checksum, False, _error(exc))
                for asset, ref in refs.items()
            }
        dense = vectors.get("DENSE", {})
        lexical = vectors.get("LEXICAL", {})
        views: dict[str, ChunkSetViewV1] = {}
        for asset, ref in refs.items():
            value = sets.get(ref.artifact_id)
            if value is None:
                views[asset] = ChunkSetViewV1(
                    ref.artifact_id, ref.checksum, False, "CHUNK_SET_NOT_FOUND"
                )
                continue
            manifest = value.get("manifest") or {}
            documents = value.get("documents") or [{}]
            pointer = pointers.get(f"current-doc:{asset}") or {}
            chunk_views: list[ChunkViewV1] = []
            for chunk_id in value.get("chunk_ids", ()):
                row = chunks.get(chunk_id)
                if row is None:
                    continue
                contract = row.get("contract") or {}
                stats = row.get("stats") or {}
                dense_payload = dense.get(chunk_id)
                lexical_pairs = lexical.get(chunk_id)
                chunk_views.append(
                    ChunkViewV1(
                        chunk_id=chunk_id,
                        ordinal=int(row.get("ordinal") or 0),
                        text=str(row.get("text") or ""),
                        token_count=int(row.get("token_count") or 0),
                        oversized=bool(row.get("oversized")),
                        content_checksum=str(contract.get("content_checksum") or ""),
                        lines=tuple(
                            ChunkLineV1(
                                element_id=str(line.get("element_id")),
                                role=str(line.get("role")),
                                text=str(line.get("text") or ""),
                                render_start=int(line.get("render_start") or 0),
                                render_end=int(line.get("render_end") or 0),
                                source_start=int(line.get("source_start") or 0),
                                source_end=int(line.get("source_end") or 0),
                                masked=int(line.get("masked") or 0),
                            )
                            for line in row.get("lines") or ()
                        ),
                        semantic_dependency_ids=tuple(
                            str(item.get("object_id"))
                            for item in row.get("semantic_dependencies") or ()
                            if isinstance(item, dict)
                        ),
                        citation_coverage_bp=row.get("citation_coverage_bp"),
                        source_coverage_bp=stats.get("source_coverage_bp"),
                        dense=None if dense_payload is None else decode_float32(dense_payload),
                        lexical=None
                        if lexical_pairs is None
                        else tuple((int(index), float(weight)) for index, weight in lexical_pairs),
                    )
                )
            views[asset] = ChunkSetViewV1(
                chunk_set_id=ref.artifact_id,
                collection_root=str(manifest.get("collection_root") or ""),
                resolved=True,
                current=pointer.get("chunk_set_id") == ref.artifact_id,
                source_batch_id=value.get("source_batch_id"),
                asset_id=documents[0].get("asset_id") if documents else None,
                chunk_ids=tuple(value.get("chunk_ids", ())),
                chunks=tuple(chunk_views),
            )
        return views

    def _embedding_sets(self, organization_id: str) -> tuple[EmbeddingSetViewV1, ...]:
        try:
            sets = _retry(self._chunks.embedding_sets, organization_id)
        except Exception:  # an unreadable index is reported by QR-012
            return ()
        views: list[EmbeddingSetViewV1] = []
        for kind in ("DENSE", "LEXICAL"):
            value = sets.get(kind)
            if not value:
                continue
            views.append(
                EmbeddingSetViewV1(
                    kind=cast(Any, kind),
                    embedding_set_id=str(value.get("embedding_set_id")),
                    execution_kind=str(value.get("execution_kind")),
                    representation=str(value.get("representation")),
                    dimension=int(value.get("dimension") or 0),
                    vector_count=int(value.get("vector_count") or 0),
                    profile_fingerprint=str(value.get("profile_fingerprint")),
                    collection_root=str(value.get("collection_root")),
                    chunk_set_ids=tuple(str(item) for item in value.get("chunk_set_ids") or ()),
                    vocabulary_size=(
                        int(value["terms"]) if isinstance(value.get("terms"), int) else None
                    ),
                )
            )
        return tuple(views)


class SemanticReviewOwnerAdapter:
    """M08 -> M06 owner effect: apply an exact outcome through the M06 runtime."""

    def __init__(self, semantic_runtime: Any) -> None:
        applier = getattr(semantic_runtime, "apply_review", None)
        if applier is None:
            raise ValueError("L2-M06-REVIEW-APPLY-NOT-COMPOSED")
        self._apply = applier

    def apply(self, outcome: Any, *, expected_root: str) -> Any:
        from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
            ApplySemanticReviewRequestV1,
        )

        return self._apply(
            ApplySemanticReviewRequestV1(
                organization_id=outcome.organization_id,
                outcome=outcome,
                expected_artifact_root=expected_root,
            )
        )

    def query(self, organization_id: str, outcome_id: str) -> Any:
        return self._apply.query(organization_id, outcome_id)


__all__ = ["QualityRunInputReader", "SemanticReviewOwnerAdapter", "decode_float32", "plain_value"]
