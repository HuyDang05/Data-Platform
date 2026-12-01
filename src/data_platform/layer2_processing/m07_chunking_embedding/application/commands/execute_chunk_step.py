"""Execute one M07 workflow step end to end.

resolve exact inputs -> read the asset's M04 chunking view and its accepted
M06 batch -> build the SEMANTIC_TEXT context header -> chunk with citations ->
lexical analysis (and dense vectors when a pinned dense profile is composed)
-> persist chunks, exclusions, links -> seal the content-addressed chunk set
-> record the step effect.  Re-delivery returns the recorded result; a re-run
over identical inputs reproduces the identical chunk set.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.m04_cleaning_normalization.public.v2.reader import (
    ChunkingInputReadRequestV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    SemanticBatchReadRequestV1,
)

from ...domain.canonicalization import artifact_id as chunk_artifact_id
from ...domain.canonicalization import chunk_key as compute_chunk_key
from ...domain.canonicalization import collection_root, domain_hash
from ...domain.citations import CitationKind, CitationSegment, citation_coverage_bp
from ...domain.errors import M07DomainError, M07ErrorCode
from ...domain.lexical import IdentifierAliasRule, LexicalAnalyzer, SynonymGroup
from ...domain.structure import PartitionKind, StructuralPartition, local_anchor
from ...ports.pipeline import (
    ChunkingInputReaderPort,
    DenseEncoderPort,
    PolicyCatalogPort,
    SemanticReaderPort,
    StoreUnitOfWorkFactory,
    TokenCounterPort,
)
from ...public.v1.batches import ChunkSetManifestV1, CoverageSummaryV1, StateCountV1
from ...public.v1.chunks import (
    ChunkCitationMapV1,
    ChunkLinkV1,
    ChunkSpanV1,
    CitationSegmentV1,
    DocumentChunkV1,
    ExcludedSourceSegmentV1,
)
from ...public.v1.common import ExactRefV1, InputMode, ProtectedPayloadRefV1
from ...public.v1.pipeline import M07ChunkSetResultV1, M07ChunkStepCommandV1
from ..chunk_builder import ChunkDraft, Exclusion, Masker, SourceElement, build_chunks
from ..dense import embed_chunk_rows
from ..semantic_text import (
    AcceptedArtifact,
    SemanticHeader,
    build_semantic_header,
    document_artifacts,
    fit_header,
)

_PAGE = 500


def analyzer_from_policy(policy: dict[str, Any]) -> LexicalAnalyzer:
    lexical = policy.get("lexical", {})
    return LexicalAnalyzer(
        synonyms=tuple(
            SynonymGroup(str(item["concept"]), tuple(str(phrase) for phrase in item["phrases"]))
            for item in lexical.get("synonyms", ())
        ),
        aliases=tuple(
            IdentifierAliasRule(str(item["pattern"]), int(item["width"]))
            for item in lexical.get("aliases", ())
        ),
        bigrams=bool(lexical.get("bigrams", True)),
        version=str(lexical.get("analyzer_version", "m07-lexical-analyzer-v1")),
    )


def lexical_profile_ref(organization_id: str, policy: dict[str, Any]) -> ExactRefV1:
    analyzer = analyzer_from_policy(policy)
    return ExactRefV1(
        owner="L2-M07",
        kind="EMBEDDING_PROFILE",
        organization_id=organization_id,
        object_id=f"lexical:{analyzer.version}"[:128],
        version=1,
        schema_name="data-platform.l2.m07.lexical-analyzer",
        schema_version="1.0",
        checksum=analyzer.root,
    )


def chunk_policy_ref(organization_id: str, policy: dict[str, Any], checksum: str) -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M07",
        kind="CHUNK_POLICY",
        organization_id=organization_id,
        object_id=str(policy["policy_id"])[:128],
        version=int(policy["version"]),
        schema_name="data-platform.l2.m07.chunk-policy",
        schema_version="1.0",
        checksum=checksum,
    )


def analysis_text(text: str, mask_token: str) -> str:
    return text.replace(mask_token, " ")


def _ref(
    organization_id: str,
    kind: str,
    object_id: str,
    checksum: str,
    *,
    schema: str,
    owner: str = "L2-M07",
    version: int = 1,
) -> ExactRefV1:
    return ExactRefV1(
        owner=owner,  # type: ignore[arg-type]
        kind=kind,
        organization_id=organization_id,
        object_id=object_id[:128],
        version=version,
        schema_name=schema,
        schema_version="1.0",
        checksum=checksum,
    )


class ExecuteChunkStep:
    def __init__(
        self,
        uow_factory: StoreUnitOfWorkFactory,
        chunking_input: ChunkingInputReaderPort,
        semantics: SemanticReaderPort | None,
        policies: PolicyCatalogPort,
        tokenizer: TokenCounterPort,
        *,
        dense: DenseEncoderPort | None = None,
        clock: Callable[[], datetime] | None = None,
        heartbeat: Callable[[], None] | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._chunking = chunking_input
        self._semantics = semantics
        self._policies = policies
        self._tokenizer = tokenizer
        self._dense = dense
        self._clock = clock or (lambda: datetime.now(UTC))
        self._heartbeat = heartbeat or (lambda: None)

    @property
    def dense(self) -> DenseEncoderPort | None:
        return self._dense

    # -- entry ----------------------------------------------------------------
    def __call__(
        self, command: M07ChunkStepCommandV1, *, heartbeat: Callable[[], None] | None = None
    ) -> M07ChunkSetResultV1:
        if heartbeat is None:
            return self._execute(command)
        previous, self._heartbeat = self._heartbeat, heartbeat
        try:
            return self._execute(command)
        finally:
            self._heartbeat = previous

    def _existing(self, organization_id: str, effect_key: str) -> M07ChunkSetResultV1 | None:
        with self._uow_factory() as uow:
            effect = uow.store.get("effects", organization_id, effect_key)
        if not isinstance(effect, dict) or "result" not in effect:
            return None
        return M07ChunkSetResultV1.model_validate({**effect["result"], "created": False})

    def _execute(self, command: M07ChunkStepCommandV1) -> M07ChunkSetResultV1:
        bundle = command.input_bundle
        organization_id = bundle.organization_id
        existing = self._existing(organization_id, command.effect_key)
        if existing is not None:
            return existing
        roles = {item.role.value: item.reference for item in bundle.inputs}
        policy_input = roles["CHUNK_POLICY"]
        policy = self._policies.document(organization_id, policy_input.checksum)
        profile_ref = lexical_profile_ref(organization_id, policy)
        if roles["EMBEDDING_PROFILE"].checksum != profile_ref.checksum:
            raise M07DomainError(M07ErrorCode.STALE_INPUT)
        analyzer = analyzer_from_policy(policy)
        masker = Masker(policy.get("masking", {}))
        normalization = roles["NORMALIZATION_BATCH"]
        elements = self._read_elements(organization_id, normalization)
        artifacts: list[AcceptedArtifact] = []
        semantic_root: str | None = None
        if command.input_mode == InputMode.SEMANTIC_TEXT:
            semantic = roles["SEMANTIC_BATCH"]
            semantic_root = semantic.checksum
            artifacts = self._read_accepted(organization_id, semantic, policy)
        self._heartbeat()
        source_roots = [normalization.checksum, *([semantic_root] if semantic_root else [])]
        # Identity from the exact pinned inputs: identical inputs reproduce the
        # identical chunk set (and its rows), whatever run or attempt executes.
        chunk_set_uuid = UUID(
            hex=domain_hash(
                "chunk-set-id:v1",
                {
                    "organization_id": organization_id,
                    "source_roots": source_roots,
                    "policy": policy_input.checksum,
                    "profile": profile_ref.checksum,
                    "tokenizer": self._tokenizer.fingerprint,
                    "input_mode": command.input_mode.value,
                },
            )[:32]
        )
        chunk_set_id = str(chunk_set_uuid)

        documents: dict[str, list[Any]] = {}
        for element in elements:
            documents.setdefault(element.normalized_output_ref.object_id, []).append(element)
        policy_ref = chunk_policy_ref(organization_id, policy, policy_input.checksum)
        tokenizer_ref = _ref(
            organization_id,
            "TOKENIZER",
            str(getattr(self._tokenizer, "tokenizer_id", "m07-tokenizer")),
            self._tokenizer.fingerprint,
            schema="data-platform.l2.m07.tokenizer",
        )
        render_config = policy.get("render", {})
        render_ref = _ref(
            organization_id,
            "RENDER_PROFILE",
            str(render_config.get("id", "m07-render-v1")),
            sha256(repr(sorted(render_config.items())).encode("utf-8")).hexdigest(),
            schema="data-platform.l2.m07.render-profile",
        )
        separator = str(render_config.get("line_separator", "\n"))
        chunk_rows: list[tuple[str, dict[str, Any]]] = []
        exclusion_rows: list[tuple[str, dict[str, Any]]] = []
        link_rows: list[tuple[str, dict[str, Any]]] = []
        documents_info: list[dict[str, Any]] = []
        all_drafts: list[tuple[ChunkDraft, str]] = []
        coverage_total = coverage_sourced = 0
        min_body_coverage = 10_000
        for output_id, items in sorted(documents.items()):
            items.sort(key=lambda value: value.ordered_index)
            first = items[0]
            access_ref = first.access_policy_ref
            header = SemanticHeader((), (), {})
            if command.input_mode == InputMode.SEMANTIC_TEXT:
                selected = document_artifacts(
                    artifacts, output_id=output_id, single_document=len(documents) == 1
                )
                header = fit_header(
                    build_semantic_header(selected, policy.get("semantic_text", {})),
                    max_tokens=int(policy["chunk"].get("max_header_tokens", 160)),
                    count=self._tokenizer.count,
                )
            source = [
                SourceElement(
                    element_id=item.element_id,
                    ordered_index=item.ordered_index,
                    role=str(item.structural_role.value),
                    section_path=tuple(item.section_path),
                    text=str(item.normalized_text or ""),
                    evidence_ref=item.evidence_ref.model_dump(mode="json"),
                )
                for item in items
            ]
            drafts, exclusions = build_chunks(
                source,
                header_text=header.text,
                config=policy["chunk"],
                policy_root=policy_input.checksum,
                tokenizer=self._tokenizer,
                masker=masker,
                separator=separator,
            )
            document = {
                "output_id": output_id,
                "output_ref": first.normalized_output_ref.model_dump(mode="json"),
                "asset_id": first.source_asset_id,
                "source_batch_id": str(normalization.object_id),
                "element_count": len(items),
                "labels": dict(header.labels),
            }
            documents_info.append(document)
            partition = StructuralPartition(
                organization_id=organization_id,
                source_ref=output_id,
                access_partition=access_ref.checksum,
                kind=PartitionKind.DOCUMENT,
                path=(),
                ordinal=0,
            )
            previous_ref: ExactRefV1 | None = None
            included = {item.element_id: len(item.normalized_text or "") for item in items}
            for exclusion in exclusions:
                included.pop(exclusion.element_id, None)
            covered: dict[str, int] = {}
            for draft in drafts:
                row, chunk_ref, body_coverage = self._chunk_row(
                    organization_id=organization_id,
                    draft=draft,
                    document=document,
                    partition=partition,
                    header=header,
                    policy_ref=policy_ref,
                    tokenizer_ref=tokenizer_ref,
                    render_ref=render_ref,
                    access_ref=access_ref,
                    output_ref=first.normalized_output_ref,
                    semantic_root=semantic_root,
                    input_mode=command.input_mode,
                    analyzer=analyzer,
                    mask_token=masker.token,
                    policy_root=policy_input.checksum,
                    chunk_set_id=chunk_set_id,
                )
                min_body_coverage = min(min_body_coverage, body_coverage)
                for line in draft.lines:
                    if line.span_role == "PRIMARY":
                        covered[line.element_id] = covered.get(line.element_id, 0) + (
                            line.source_end - line.source_start
                        )
                chunk_rows.append((row["chunk"]["artifact_id"], row))
                all_drafts.append((draft, row["chunk"]["artifact_id"]))
                if previous_ref is not None:
                    for kind, source_ref, target_ref in (
                        ("NEXT", previous_ref, chunk_ref),
                        ("PREVIOUS", chunk_ref, previous_ref),
                    ):
                        link = ChunkLinkV1(
                            organization_id=organization_id,
                            link_id=domain_hash(
                                "chunk-link:v1", [source_ref.object_id, target_ref.object_id, kind]
                            )[:64],
                            from_chunk_ref=source_ref,
                            to_chunk_ref=target_ref,
                            kind=kind,  # type: ignore[arg-type]
                            justification_ref=policy_ref,
                            access_policy_ref=access_ref,
                        )
                        link_rows.append((link.link_id, {"link": link.model_dump(mode="json")}))
                previous_ref = chunk_ref
            coverage_total += sum(included.values())
            coverage_sourced += sum(
                min(covered.get(element_id, 0), size) for element_id, size in included.items()
            )
            for exclusion in exclusions:
                identity, value = self._exclusion_row(organization_id, exclusion, policy_ref)
                exclusion_rows.append(
                    (f"{chunk_set_id}:{identity}", {**value, "aggregate_id": chunk_set_id})
                )
        self._heartbeat()

        chunk_ids = [identity for identity, _ in chunk_rows]
        root = collection_root(
            "chunk-set",
            [
                *(row["chunk"]["content_checksum"] for _, row in chunk_rows),
                *(f"excluded:{identity}" for identity, _ in exclusion_rows),
            ],
        )
        dense_rows = self._dense_vectors(organization_id, chunk_set_id, chunk_rows)
        manifest = self._manifest(
            organization_id=organization_id,
            chunk_set_uuid=chunk_set_uuid,
            source_roots=source_roots,
            policy_ref=policy_ref,
            profile_ref=profile_ref,
            root=root,
            chunk_rows=chunk_rows,
            excluded=len(exclusion_rows),
            coverage=(coverage_total, coverage_sourced, min_body_coverage),
        )
        summary = {
            "input_mode": command.input_mode.value,
            "documents": len(documents_info),
            "elements": len(elements),
            "chunks": len(chunk_rows),
            "excluded": len(exclusion_rows),
            "excluded_by_reason": dict(
                Counter(str(value["reason_code"]) for _, value in exclusion_rows)
            ),
            "semantic_artifacts": len(artifacts),
            "header_dependencies": len(
                {dep["object_id"] for _, row in chunk_rows for dep in row["semantic_dependencies"]}
            ),
            "tokens": sum(draft.token_count for draft, _ in all_drafts),
            "under_min": sum(draft.under_min_reason is not None for draft, _ in all_drafts),
            "oversized": sum(draft.oversized for draft, _ in all_drafts),
            "masked": sum(draft.masked_count for draft, _ in all_drafts),
            "dense": None
            if self._dense is None
            else {"profile": self._dense.profile_id, "vectors": len(dense_rows)},
        }
        chunk_set_row = {
            "aggregate_id": (documents_info[0]["asset_id"] if documents_info else None),
            "state": "COMMITTED",
            "chunk_set_id": chunk_set_id,
            "manifest": manifest.model_dump(mode="json"),
            "chunk_ids": chunk_ids,
            "documents": documents_info,
            "input_mode": command.input_mode.value,
            "policy_checksum": policy_input.checksum,
            "analyzer_root": profile_ref.checksum,
            "source_batch_id": str(normalization.object_id),
            "semantic_root": semantic_root,
            "summary": {key: value for key, value in summary.items() if key != "dense"},
        }
        result = M07ChunkSetResultV1(
            organization_id=organization_id,
            chunk_set_id=chunk_set_uuid,
            collection_root=root,
            input_mode=command.input_mode,
            chunk_count=len(chunk_rows),
            excluded_count=len(exclusion_rows),
            created=True,
        )
        for start in range(0, len(chunk_rows), 200):
            with self._uow_factory() as uow:
                uow.store.append_many("chunks", organization_id, chunk_rows[start : start + 200])
                uow.commit()
        with self._uow_factory() as uow:
            if exclusion_rows:
                uow.store.append_many("exclusions", organization_id, exclusion_rows)
            if link_rows:
                uow.store.append_many("links", organization_id, link_rows)
            if dense_rows:
                uow.store.upsert_many("shards", organization_id, dense_rows)
            uow.store.append("chunk_sets", organization_id, chunk_set_id, chunk_set_row)
            for document in documents_info:
                key = document["asset_id"] or document["output_id"]
                uow.store.upsert(
                    "checkpoints",
                    organization_id,
                    f"current-doc:{key}",
                    {
                        "aggregate_id": chunk_set_id,
                        "chunk_set_id": chunk_set_id,
                        "asset_id": document["asset_id"],
                        "output_id": document["output_id"],
                        "source_batch_id": document["source_batch_id"],
                        "collection_root": root,
                        "run_id": str(bundle.run_id),
                    },
                )
            uow.store.append(
                "effects",
                organization_id,
                command.effect_key,
                {
                    "aggregate_id": chunk_set_id,
                    "result": result.model_dump(mode="json", exclude={"created"}),
                    "summary": summary,
                    "run_id": str(bundle.run_id),
                    "step_id": str(bundle.step_id),
                },
            )
            uow.commit()
        return result

    # -- upstream -------------------------------------------------------------
    def _read_elements(self, organization_id: str, normalization: ExactRefV1) -> list[Any]:
        elements: list[Any] = []
        cursor: str | None = None
        while True:
            page = self._chunking.read_chunking_page(
                ChunkingInputReadRequestV2(
                    organization_id=organization_id,
                    batch_id=UUID(str(normalization.object_id)),
                    batch_version=normalization.version,
                    root_checksum=normalization.checksum,
                    cursor=cursor,
                    page_size=_PAGE,
                )
            )
            if (
                page.organization_id != organization_id
                or page.root_checksum != normalization.checksum
            ):
                raise M07DomainError(M07ErrorCode.STALE_INPUT)
            for element in page.elements:
                if element.normalized_text is None:
                    raise M07DomainError(M07ErrorCode.EVIDENCE_UNRESOLVABLE)
                elements.append(element)
            cursor = page.next_cursor
            if cursor is None:
                return elements

    def _read_accepted(
        self, organization_id: str, semantic: ExactRefV1, policy: dict[str, Any]
    ) -> list[AcceptedArtifact]:
        if self._semantics is None:
            raise M07DomainError(M07ErrorCode.CAPABILITY_UNAVAILABLE)
        bases = set(policy.get("semantic_text", {}).get("accepted_bases", ("MACHINE",)))
        request = SemanticBatchReadRequestV1(
            organization_id=organization_id,
            consumer_module="L2-M07",
            batch_id=str(semantic.object_id),
            batch_version=semantic.version,
            collection_root=semantic.checksum,
            view="ACCEPTED_ONLY",
            page_number=1,
            page_size=_PAGE,
        )
        self._semantics.resolve(request)
        references: list[Any] = []
        while True:
            page = self._semantics.read_page(request)
            references.extend(
                item
                for item in page.items
                if item.disposition == "ACCEPTED" and item.acceptance_basis in bases
            )
            if page.next_page_number is None:
                break
            request = request.model_copy(update={"page_number": page.next_page_number})
        if not references:
            return []
        bodies = self._semantics.read_artifacts(organization_id, references)
        accepted: list[tuple[dict[str, Any], dict[str, Any]]] = []
        payload_ids: list[str] = []
        for response in bodies:
            body = response.artifact.model_dump(mode="json")
            if (body.get("disposition") or {}).get("state") != "ACCEPTED":
                continue  # defence in depth: the body must agree with the page view
            accepted.append((response.reference.model_dump(mode="json"), body))
            payload = body.get("payload") or {}
            if payload.get("payload_checksum"):
                payload_ids.append(str(payload["payload_checksum"]))
        payloads = (
            self._semantics.read_payloads(organization_id, payload_ids) if payload_ids else {}
        )
        return [
            AcceptedArtifact(
                reference,
                body,
                payloads.get(str((body.get("payload") or {}).get("payload_checksum") or "")),
            )
            for reference, body in accepted
        ]

    # -- contracts --------------------------------------------------------------
    def _chunk_row(
        self,
        *,
        organization_id: str,
        draft: ChunkDraft,
        document: dict[str, Any],
        partition: StructuralPartition,
        header: SemanticHeader,
        policy_ref: ExactRefV1,
        tokenizer_ref: ExactRefV1,
        render_ref: ExactRefV1,
        access_ref: ExactRefV1,
        output_ref: ExactRefV1,
        semantic_root: str | None,
        input_mode: InputMode,
        analyzer: LexicalAnalyzer,
        mask_token: str,
        policy_root: str,
        chunk_set_id: str,
    ) -> tuple[dict[str, Any], ExactRefV1, int]:
        text = draft.text
        text_checksum = sha256(text.encode("utf-8")).hexdigest()
        segments: list[tuple[int, int, str, dict[str, Any] | None]] = []
        if draft.header_length:
            segments.append((0, draft.header_length, "GENERATED_LABEL", None))
        previous_end = draft.header_length
        for line in draft.lines:
            if line.render_start > previous_end:
                segments.append((previous_end, line.render_start, "GENERATED_SEPARATOR", None))
            for piece in line.pieces:
                segments.append(
                    (piece.render_start, piece.render_end, piece.kind, line.evidence_ref)
                )
            previous_end = line.render_end
        domain_segments = tuple(
            CitationSegment(
                start, end, CitationKind(kind), None if ref is None else ref["object_id"]
            )
            for start, end, kind, ref in segments
        )
        coverage = citation_coverage_bp(domain_segments, len(text))
        generated = sum(
            end - start
            for start, end, kind, _ in segments
            if kind in {"GENERATED_LABEL", "GENERATED_SEPARATOR"}
        )
        sourced = sum(
            end - start for start, end, kind, _ in segments if kind in {"SOURCE", "MASK_TOKEN"}
        )
        body_length = len(text) - generated
        # Every non-generated character must be cited (catches rendering drift).
        body_coverage = (
            10_000 if body_length <= 0 else min(10_000, round(sourced * 10_000 / body_length))
        )
        citation_root = domain_hash(
            "citation-segments:v1",
            [
                (start, end, kind, None if ref is None else ref["checksum"])
                for start, end, kind, ref in segments
            ],
        )
        primary = [line for line in draft.lines if line.span_role == "PRIMARY"]
        key = compute_chunk_key(
            organization_id=organization_id,
            partition_key=partition.key,
            local_anchor=local_anchor(
                partition,
                element_id=primary[0].element_id if primary else "empty",
                relative_ordinal=draft.ordinal,
            ),
            primary_span_checksums=[line.source_checksum for line in primary],
            policy_root=policy_root,
        )
        source_roots = [output_ref.checksum, *([semantic_root] if semantic_root else [])]
        artifact = chunk_artifact_id(
            chunk_key_value=key,
            source_version_roots=source_roots,
            text_checksum=text_checksum,
            citation_root=citation_root,
        )
        citation_map = ChunkCitationMapV1(
            organization_id=organization_id,
            citation_map_id=f"cm-{artifact[:60]}",
            version=1,
            chunk_artifact_id=artifact,
            rendered_text_checksum=text_checksum,
            rendered_length_cp=len(text),
            segments=tuple(
                CitationSegmentV1(
                    render_start_cp=start,
                    render_end_cp_exclusive=end,
                    kind=kind,  # type: ignore[arg-type]
                    source_span_ref=None if ref is None else ExactRefV1.model_validate(ref),
                )
                for start, end, kind, ref in segments
            ),
            citation_coverage_bp=coverage,
            access_policy_ref=access_ref,
            checksum=citation_root,
        )
        spans = tuple(
            ChunkSpanV1(
                organization_id=organization_id,
                span_id=f"{artifact[:48]}:{position}",
                source_ref=ExactRefV1.model_validate(line.evidence_ref),
                start_cp=line.source_start,
                end_cp_exclusive=line.source_end,
                role=line.span_role,  # type: ignore[arg-type]
                evidence_ref=ExactRefV1.model_validate(line.evidence_ref),
            )
            for position, line in enumerate(draft.lines)
        )
        dependencies = tuple(ExactRefV1.model_validate(item) for item in header.dependencies)
        content_checksum = domain_hash(
            "chunk-content:v1",
            {
                "artifact_id": artifact,
                "text_checksum": text_checksum,
                "citation_root": citation_root,
                "dependencies": [item.checksum for item in dependencies],
                "policy": policy_root,
            },
        )
        chunk = DocumentChunkV1(
            organization_id=organization_id,
            artifact_id=artifact,
            version=1,
            chunk_set_id=chunk_set_id,
            chunk_key=key,
            ordinal=draft.ordinal,
            input_mode=input_mode,
            source_version_refs=(output_ref,),
            ordered_spans=spans,
            section_path=draft.section_path[:32],
            chunk_policy_ref=policy_ref,
            tokenizer_ref=tokenizer_ref,
            render_profile_ref=render_ref,
            text=ProtectedPayloadRefV1(
                payload_ref=f"m07-chunk-text:{text_checksum}",
                payload_checksum=text_checksum,
                encryption_key_ref="l2-m07-chunk-store-v1",
            ),
            text_checksum=text_checksum,
            token_count=draft.token_count,
            context_token_count=min(700, draft.context_tokens),
            citation_map_ref=_ref(
                organization_id,
                "CITATION_MAP",
                citation_map.citation_map_id,
                citation_root,
                schema="data-platform.l2.m07.chunk-citation-map",
            ),
            access_policy_ref=access_ref,
            sensitivity="INTERNAL",  # type: ignore[arg-type]
            oversized=draft.oversized,
            oversize_reason="INDIVISIBLE_BLOCK" if draft.oversized else None,
            under_min_reason=draft.under_min_reason,
            semantic_dependency_refs=dependencies,
            incomplete_context=draft.incomplete_context,
            content_state="VALIDATED",  # type: ignore[arg-type]
            embedding_state="QUEUED",  # type: ignore[arg-type]
            content_checksum=content_checksum,
        )
        analysis = analyzer.analyze(analysis_text(text, mask_token))
        chunk_json = chunk.model_dump(mode="json")
        row = {
            "aggregate_id": chunk_set_id,
            "chunk_set_id": chunk_set_id,
            "state": "VALIDATED",
            "chunk": chunk_json,
            "citation_map": citation_map.model_dump(mode="json"),
            "text": text,
            "header": draft.header_text,
            "lines": [
                {
                    "element_id": line.element_id,
                    "line_number": line.ordered_index + 1,
                    "role": line.span_role,
                    "text": line.text,
                    "render_start": line.render_start,
                    "render_end": line.render_end,
                    "source_start": line.source_start,
                    "source_end": line.source_end,
                    "masked": sum(piece.kind == "MASK_TOKEN" for piece in line.pieces),
                }
                for line in draft.lines
            ],
            "document": {
                "asset_id": document["asset_id"],
                "output_id": document["output_id"],
                "source_batch_id": document["source_batch_id"],
            },
            "labels": dict(header.labels),
            "semantic_dependencies": [item.model_dump(mode="json") for item in dependencies],
            "lexical": {"terms": dict(sorted(analysis.terms.items())), "length": analysis.length},
            "stats": {
                "token_count": draft.token_count,
                "primary_tokens": draft.primary_tokens,
                "context_tokens": draft.context_tokens,
                "header_tokens": self._tokenizer.count(draft.header_text)
                if draft.header_text
                else 0,
                "masked": draft.masked_count,
                "citation_coverage_bp": coverage,
                "source_coverage_bp": body_coverage,
            },
        }
        chunk_ref = _ref(
            organization_id,
            "DOCUMENT_CHUNK",
            artifact,
            content_checksum,
            schema="data-platform.l2.m07.document-chunk",
        )
        return row, chunk_ref, body_coverage

    def _exclusion_row(
        self, organization_id: str, exclusion: Exclusion, policy_ref: ExactRefV1
    ) -> tuple[str, dict[str, Any]]:
        value = ExcludedSourceSegmentV1(
            organization_id=organization_id,
            source_span_ref=ExactRefV1.model_validate(exclusion.evidence_ref),
            rule_ref=_ref(
                organization_id,
                "LOW_VALUE_RULE",
                "m07-low-value-v1",
                sha256(b"m07-low-value-v1:EMPTY|PUNCTUATION_ONLY").hexdigest(),
                schema="data-platform.l2.m07.low-value-rule",
            ),
            reason_code=exclusion.reason,
            character_count=exclusion.character_count,
            token_count=exclusion.token_count,
            audit_ref=policy_ref,
        )
        return exclusion.element_id, {
            "exclusion": value.model_dump(mode="json"),
            "reason_code": exclusion.reason,
            "line_number": exclusion.ordered_index + 1,
        }

    def _manifest(
        self,
        *,
        organization_id: str,
        chunk_set_uuid: UUID,
        source_roots: list[str],
        policy_ref: ExactRefV1,
        profile_ref: ExactRefV1,
        root: str,
        chunk_rows: list[tuple[str, dict[str, Any]]],
        excluded: int,
        coverage: tuple[int, int, int],
    ) -> ChunkSetManifestV1:
        chunk_set_id = str(chunk_set_uuid)
        total, sourced, minimum = coverage
        summary = (
            CoverageSummaryV1(
                primary_coverage_bp=10_000
                if total == 0
                else min(10_000, round(sourced * 10_000 / total)),
                citation_coverage_bp=minimum,
                metric_state="MEASURED",
            )
            if chunk_rows
            else CoverageSummaryV1(metric_state="NOT_APPLICABLE", reason="NO_DOCUMENT_CONTENT")
        )
        receipt = _ref(
            organization_id,
            "CHUNK_SET_RECEIPT",
            chunk_set_id,
            domain_hash("chunk-set-receipt:v1", [chunk_set_id, root]),
            schema="data-platform.l2.m07.chunk-set-receipt",
        )
        return ChunkSetManifestV1(
            organization_id=organization_id,
            chunk_set_id=chunk_set_id,
            version=1,
            session_id=chunk_set_uuid,
            source_roots=tuple(source_roots),
            chunk_policy_ref=policy_ref,
            embedding_profile_ref=profile_ref,
            ordered_chunks_ref=_ref(
                organization_id,
                "CHUNK_PAGE",
                chunk_set_id,
                root,
                schema="data-platform.l2.m07.chunk-page",
            ),
            chunk_count=len(chunk_rows),
            content_counts=(StateCountV1(state="VALIDATED", count=len(chunk_rows)),),
            embedding_counts=(StateCountV1(state="QUEUED", count=len(chunk_rows)),),
            coverage=summary,
            skipped_elements_ref=(
                _ref(
                    organization_id,
                    "EXCLUSION_SET",
                    chunk_set_id,
                    domain_hash("exclusions:v1", [chunk_set_id, excluded]),
                    schema="data-platform.l2.m07.exclusion-set",
                )
                if excluded
                else None
            ),
            state="COMMITTED",  # type: ignore[arg-type]
            collection_root=root,
            terminal_checkpoint_ref=receipt,
            staging_receipt_ref=receipt,
        )

    # -- dense (profile B, only when a pinned encoder is composed) --------------
    def _dense_vectors(
        self, organization_id: str, chunk_set_id: str, chunk_rows: list[tuple[str, dict[str, Any]]]
    ) -> list[tuple[str, dict[str, Any]]]:
        if self._dense is None:
            return []
        shard = embed_chunk_rows(
            self._uow_factory,
            self._dense,
            organization_id,
            chunk_set_id,
            chunk_rows,
            heartbeat=self._heartbeat,
        )
        return [] if shard is None else [shard]


__all__ = [
    "ExecuteChunkStep",
    "analysis_text",
    "analyzer_from_policy",
    "chunk_policy_ref",
    "lexical_profile_ref",
]
