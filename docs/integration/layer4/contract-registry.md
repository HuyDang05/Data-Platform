# Layer 4 contract registry

> **Historical record of formal status, as of the dates written below** (noted 2026-11-26). A `DRAFT`,
> `BLOCKED` or `PENDING` entry means that formal evidence was not produced, not that the code is missing.
> Current behaviour: [system-overview](../../architecture/system-overview.md). Links to `evidence/`
> folders refer to files removed on 2026-11-24 (read them from git history, commit `aaefcdba`).

Status recorded 2026-11-21 at baseline `d6b22672ce6507909dcd849433b5f59c9a441020`.
Every L4-M02 entry is **DRAFT**; registration is not runtime publication or checkpoint PASS.

| Contract | Producer | Consumers | Maturity | Compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m02.planning-request.v1` | L4-M01/M08 orchestration | L4-M02 | DRAFT | `tests/layer4/contract/retrieval_planner/test_v1_schema_parity.py` |
| `data-platform.l4.m02.planning-decision.v1` | L4-M02 | L4-M01 | DRAFT | schema/examples and M01-shape fixture |
| `data-platform.l4.m02.retrieval-plan.v1` | L4-M02 | L4-M03-M07 | DRAFT | public-surface and consumer compatibility fixtures |

V1 rejects unknown fields and major versions. Changes to mode, reason, step, necessity, binding,
filter, budget or dependency semantics require V2 and a migration/consumer decision. Additive optional
diagnostics require producer/consumer tests.

Blocked producer dependencies: accepted L4-M08 policy context, L3-M02 query-profile source,
L3-M03/M04 CURRENT token mapping, heterogeneous filter pushdown and the absent
`DocumentMention -> Order` relation. No private import or synthesized compatibility is permitted.

## L4-M03 DRAFT additions

| Contract | Producer | Consumers | Maturity | Compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m03.structured-execution.v1` | L4-M02/M08 composition | L4-M03 | DRAFT | `tests/layer4/contract/structured_retriever/test_v1_schema_parity.py` and producer compatibility tests |
| `data-platform.l4.m03.structured-result.v1` | L4-M03 | L4-M01/M06/M07 | DRAFT | strict result examples and status/integrity tests |

M03 runtime availability is disabled. Registration records implemented schemas only; it does not
mean that M02, M08, or L3-M01 accepted the dependency decision.

## L4-M08 DRAFT additions

Recorded 2026-11-22 against source baseline `3604c9ce2c06f9080cc151a811e6aa103a2dd54e`
with the M08 implementation candidate in a dirty worktree.

| Contract | Producer | Consumers | Maturity | Schema SHA-256 / compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m08.policy-decision.v1` | L5 policy authority or governed PoC/M08 | M01/M08 | DRAFT | `d2155153336fdabd8309e2af80872e21a38867e184112374095a0cd38cd58f7b`; `tests/layer4/contract/access_policy/` |
| `data-platform.l4.m08.authorized-query-context.v1` | M08 | M01-M07 | DRAFT | `18cdd58d008d881d391d0e8c58095cfd37e3cf3b27dc4be94cee754c83d84b1d`; lossless/fail-closed adapter tests |
| `data-platform.l4.m08.enforcement.v1` | producer adapters/M08 | M01/M07/M08 | DRAFT | `c06b2ba2c56907b2a587c6bfe4d1796486080a8309251954c5e0666391b3136d`; capability, hit and POST tests |
| `data-platform.l4.m08.revalidation-audit.v1` | policy/snapshot authorities/M08 | M01/audit owner | DRAFT | `394e5b083d1c1eff6274616837924f89889798e5e658c818e8a2f6c16f429b32`; race, safe-audit and release-gate tests |

V1 normalizes owner checksum spellings only at adapters and rejects unknown fields/states. Changes
to decision, filter, action, status or retry semantics require V2. The PoC catalog and local tests
are `LOCAL_CANDIDATE`; registration does not publish the contracts, accept producer capabilities,
provide Layer 5 policy authority, or promote CP02-CP06. M08 stays disabled by default.

## L4-M07 DRAFT additions

Recorded 2026-11-22 against implementation baseline `7f9385f698d9cd7f9002d3ef952c309006b8fe61`
with a dirty worktree containing the M07 candidate.

| Contract | Producer | Consumers | Maturity | Schema SHA-256 / compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m07.compose-request.v1` | L4-M01 orchestration from M02/M08/M03-M06 | L4-M07 | DRAFT | `f9220fde5615256a62e950d0e7c41d4447666f72c68856d52260d0a30b21422e`; `tests/layer4/contract/context_evidence_composer/` |
| `data-platform.l4.m07.composed-context.v1` | L4-M07 | L4-M08 POST and L4-M01 | DRAFT | `009b95ff1a024359da23a73c9c6041aa28fe2961f1002d3418e4b3c7ef8aa2c9`; schema parity, POST-address, and handoff candidate tests |

M07 is disabled by default. Registration records strict schemas and local compatibility evidence;
it does not publish a client response, accept the missing M08 context/POST contract, close D-02
through D-08, or promote CP00/CP02-CP06. Changes to identity, support/citation, score, status,
disposition, redaction-address, or locator semantics require V2.

## L4-M05 DRAFT additions

| Contract | Producer | Consumers | Maturity | Schema SHA-256 / compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m05.graph-execution.v1` | L4-M01/M02/M08 composition | L4-M05 | DRAFT | `47be44c7d9218c5af6c9547dd3d527df2cf05586c4cc3b47cf34e7b63323080e`; `tests/layer4/contract/graph_retriever/` |
| `data-platform.l4.m05.graph-result.v1` | L4-M05 | L4-M01/M06/M07/M08 | DRAFT | `11a8a6a305426e4facc6acfd4e05ecc3910ef839e184cbef135909be46c0a4c7`; topology/evidence/handoff fixtures |

M05 capability is disabled by default. Registration records implemented strict schemas and local
compatibility evidence only. It does not mean M02/M08/L3-M03/L3-M04 contracts or real Neo4j serving
are accepted or available.

## L4-M05 DRAFT additions

| Contract | Producer | Consumers | Maturity | Schema SHA-256 / compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m05.graph-execution.v1` | L4-M01/M02/M08 composition | L4-M05 | DRAFT | `47be44c7d9218c5af6c9547dd3d527df2cf05586c4cc3b47cf34e7b63323080e`; `tests/layer4/contract/graph_retriever/` |
| `data-platform.l4.m05.graph-result.v1` | L4-M05 | L4-M01/M06/M07/M08 | DRAFT | `11a8a6a305426e4facc6acfd4e05ecc3910ef839e184cbef135909be46c0a4c7`; topology/evidence/handoff fixtures |

M05 capability is disabled by default. Registration records implemented strict schemas and local
compatibility evidence only. It does not mean M02/M08/L3-M03/L3-M04 contracts or real Neo4j serving
are accepted or available.

## L4-M04 DRAFT additions

| Contract | Producer | Consumers | Maturity | Schema SHA-256 / compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m04.semantic-execution.v1` | L4-M02/M08 composition | L4-M04 | DRAFT | `d38d24caec2d431445f65a2e9b2a74c23aa0bd4d9a0af8287984b39a8035d30e`; `tests/layer4/contract/semantic_retriever/` |
| `data-platform.l4.m04.semantic-result.v1` | L4-M04 | L4-M01/M07 | DRAFT | `401a17f2b666a88cda1d7addfa569f8edda95e4cf18c68b55b5d8978f6ceec3f`; pointer/fusion/handoff fixtures |

M04 capability is disabled by default. Registration records strict implemented schemas and local
compatibility evidence only. It does not mean query-preparation, M08 PRE_RANK, L3 CURRENT binding,
pgvector or M07 composition capabilities are accepted or available.

## L4-M04 DRAFT additions

| Contract | Producer | Consumers | Maturity | Schema SHA-256 / compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m04.semantic-execution.v1` | L4-M02/M08 composition | L4-M04 | DRAFT | `d38d24caec2d431445f65a2e9b2a74c23aa0bd4d9a0af8287984b39a8035d30e`; `tests/layer4/contract/semantic_retriever/` |
| `data-platform.l4.m04.semantic-result.v1` | L4-M04 | L4-M01/M07 | DRAFT | `401a17f2b666a88cda1d7addfa569f8edda95e4cf18c68b55b5d8978f6ceec3f`; pointer/fusion/handoff fixtures |

M04 capability is disabled by default. Registration records strict implemented schemas and local
compatibility evidence only. It does not mean query-preparation, M08 PRE_RANK, L3 CURRENT binding,
pgvector or M07 composition capabilities are accepted or available.

## L4-M03 DRAFT additions

| Contract | Producer | Consumers | Maturity | Compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m03.structured-execution.v1` | L4-M02/M08 composition | L4-M03 | DRAFT | `tests/layer4/contract/structured_retriever/test_v1_schema_parity.py` and producer compatibility tests |
| `data-platform.l4.m03.structured-result.v1` | L4-M03 | L4-M01/M06/M07 | DRAFT | strict result examples and status/integrity tests |

M03 runtime availability is disabled. Registration records implemented schemas only; it does not
mean that M02, M08, or L3-M01 accepted the dependency decision.

## L4-M01 ACCEPTED_LOCAL additions

Recorded 2026-11-23 after Huy approved OQ-01 through OQ-05. This is local contract
acceptance only; real producer/consumer CP02 and measured CP06 remain BLOCKED.

| Contract | Producer | Consumers | Maturity | Compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m01.knowledge-query.v1` | L4-M01 | M01 application | ACCEPTED_LOCAL | CP00 schema/runtime/example/OpenAPI parity |
| `data-platform.l4.m01.governed-knowledge-response.v1` | L4-M01 | applications and agents | ACCEPTED_LOCAL | CP00 referential and negative contract tests |
| `data-platform.l4.m01.safe-error.v1` | L4-M01/shared | enabled REST consumers | ACCEPTED_LOCAL | shared `ErrorEnvelope`, concealment and REST mapping tests |
| `data-platform.l4.m01.audit-metadata.v1` | L4-M01 | audit sink | ACCEPTED_LOCAL | allowlist/redaction tests; real acknowledgement target BLOCKED |
| `data-platform.l4.m01.capability-snapshot.v1` | L4-M01 | operators and clients | ACCEPTED_LOCAL | fail-closed CP01 projection; real dependency readiness BLOCKED |

Evidence: `integration/layer4/evidence/CP00/README.md` and
`integration/layer4/evidence/CP01/README.md`. Code presence never promotes an upstream
DRAFT/BLOCKED dependency or publishes an unavailable capability.

### L4-M08 V1 identifier widening (2026-11-23)

The shared M08 identifier pattern now admits `_` (`^[A-Za-z0-9][A-Za-z0-9_.:-]*$`) in the model
and all four JSON schemas. Reason: L4-M01 purposes are `^[A-Z][A-Z0-9_]*$` (e.g.
`COMPLAINT_HANDLING`) and principal roles such as `support_agent` were rejected by M08, so the
M01→M08 handoff could not carry them. The change only accepts previously rejected values (no
accepted value changes meaning); contracts stay DRAFT V1. The schema SHA-256 values listed above
predate this change and are informational only.

### Step 4 producer contracts and L4-M04 fusion errata (2026-11-23)

- New DRAFT producer port `data-platform.l2.m07.query-preparation.v2` (L2-M07 public V2,
  `QueryPreparationPortV2`): question text → prepared lexical weights (pinned analyzer +
  vocabulary, `NO_KNOWN_TERMS` when no indexed term) or a normalized dense vector (pinned encoder
  fingerprint). Consumer: L4-M04 via `layer4/wiring`. Refuses rather than prepare in another space.
- New DRAFT read `data-platform.l3.m02.serving-profiles.v1` (L3-M02 `VectorProfileCatalogPortV1`):
  profiles with vectors that are visible members of one manifest; same authorization and CURRENT
  tuple as search; metadata only.
- L4-M04 INV08 errata: HYBRID fuses on the chunk key `(organization, scope, manifest_id,
  manifest_version, chunk_id, chunk_version)`. With `profile_root` in the fusion key, a chunk found
  by the lexical and the dense profile (whose roots always differ) was never merged and HYBRID
  emitted it twice (M07 then rejected duplicate assertion IDs). The fused candidate keeps the
  lexical profile identity; per-list identity checks are unchanged.

### Chunk content hydration (2026-11-23)

Owner decision (OQ-03 of L4-M04 / D-02 of L4-M07): **L3-M02 publishes, L4-M04 calls, L4-M07
consumes**. L4-M06 is not involved (chunk text is not catalog/lineage data) and L4-M07 still never
fetches.

- New DRAFT read `data-platform.l3.m02.chunk-content.v1` (`ChunkContentPortV1.read_content`): exact
  `(chunk_id, chunk_version)` keys bound to the hit's citation checksum, same authorization and
  visibility as search, ≤ 20 chunks, bounded code points. Returns only citation-map `SOURCE` /
  `MASK_TOKEN` spans of the masked rendering (generated labels/separators are never quotable);
  the stored text checksum is verified on read. Absent, hidden and stale keys are reported alike.
- L4-M04 `SemanticCandidateV1`: `hydration_status` adds `HYDRATED` with `content`
  (`HydratedContentV1`, bound to the candidate's citation checksum). Hydration is additive: a
  failed or partial read leaves candidates `POINTER_ONLY`.
- L4-M07 M04 adapter: a hydrated candidate becomes a `DOCUMENT_STATEMENT` quoting the spans
  verbatim (`PROVES`), lineage `PARTIAL` with `SOURCE_PAGE_LOCATOR_UNAVAILABLE` because the
  original page/line is not published; pointer-only candidates stay `SEMANTIC_RELEVANCE`.
- L4-M01 projection: one `SPAN` citation per quoted span (`document_id = chunk:<id>@<version>`,
  `offset_unit = UNICODE_CODE_POINT`).

### Graph lane errata (2026-11-23)

- L4-M05 `CurrentGraphBindingV1.graph_projection_version` is optional/informational: L3-M03 binds
  CURRENT reads to the manifest checksum, and the L4-M05 adapter now sends
  `current_token = manifest_checksum` (it sent the M04 head token, which L3-M03 never accepts).
- L4-M07 GRAPH_RELATION assertions use the relation id as subject (one claim per stored edge).
- L4-M07 relays producer warning codes as `L4-M07-UPSTREAM-<code without L4->` (its public
  `warning_codes` pattern admits only its own namespace).
- L3-M03 `GraphEdgeV1.evidence_reference_ids` (additive, default `()`): the relation's
  `EvidencePointerV1.reference_ids` (the L2-M05 relation record), stored since graph migration
  `l3m03_0004` (which backfilled earlier rows). L4-M05 maps it; wiring declares
  `edge_evidence = PUBLIC_POINTERS`; an empty tuple is still an `EDGE_POINTER_MISSING` gap.

### Identity lookup errata (2026-11-23, step 6)

- L3-M01 read adds `LookupEntityQueryV1` (`LOOKUP_ENTITY`: key_kind NAME/CODE/EMAIL/PHONE, match
  EXACT/PREFIX, entity_types) returning `CANONICAL_ENTITY` items of the bound manifest.
- L3-M01 write adds `CuratedWriteRequestV1.member_output_refs` (`MemberOutputRefV1`; additive,
  default empty, outside the item root). Curated head is now `l3m01_0003`.
- L4-M01 `RetrievalPlan.needs_disambiguation` (default False); an empty plan composes as
  `NO_MATCH` (`L4_IDENTITY_NOT_FOUND`) or `NEEDS_DISAMBIGUATION` (`L4_IDENTITY_AMBIGUOUS`).

### REST readiness errata (2026-11-23)

- `layer4_unified_access_{request,response}_max_bytes` and `..._deadline_seconds` now reach the
  M01 `BoundaryLimits` (they were declared but unused); the deadline default is 30 s (was 5 s).
- `layer4_unified_access_organization_id` (default: `tenant_id`) sets the organization of REST
  principals, so the knowledge tenant (`thesis-org`) can differ from the platform tenant.
- Results without an admitted assertion (`gap_codes = ["NO_ASSERTION"]`) carry a non-factual
  `statement` label and `wording_strength = "CONTEXT_ONLY"`.
- M01 cursors are not issued (no `CursorPort` is wired); the cursor key file stays required.
- L3-M01 read adds `ListEntityRecordsQueryV1` (`LIST_ENTITY_RECORDS`: the curated records whose M04
  output checksum is a member slice of the entity); L4-M03 adds the matching directive. The L4
  structured branch reads GET_ENTITY + LIST_FACTS + LIST_ENTITY_RECORDS (5 records). Curated head
  is `l3m01_0004` (expression index on `body ->> 'item_checksum'`; 26 s per customer without it).
- L4-M08 `RedactionActionV1.pointer` accepts multi-token JSON pointers (RFC 6901); the old pattern
  admitted one token only, so masking a nested e-mail/phone failed the request.
- M07 structured-field statements render the plain normalized value (``/customer_code =
  QH-CUST-001139``), the typed value is unchanged.
