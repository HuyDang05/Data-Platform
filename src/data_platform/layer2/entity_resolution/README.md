# L2-M05 Entity Resolution & Record Linkage

M05 decides which normalized records and document mentions are the same real-world entity, builds
canonical entity snapshots and typed relations, and keeps the evidence and provenance of every
decision. It consumes only M04 public outputs and emits complete, checksum-bound batches for M06 and
M08. M05 assigns no business meaning and has no LLM decision path.

## Model

* **Entity types**: `CUSTOMER`, `ORDER`, `TICKET_COMPLAINT`, `DOCUMENT_MENTION`.
* **Relations** (`domain/relations.py`): `PLACED` (customer → order), `RAISED_BY` (ticket →
  customer), `CONCERNS_ORDER` (ticket → order), `MENTIONS` (mention → customer), `COREFERS_WITH` and
  `MENTIONS_POLICY` (mention → mention).
* **Document mentions**: customer, order and ticket codes, e-mail, phone and policy references found
  in M04 document elements. Identifier aliases (`IdentifierAliasV1`) map code variants such as
  `QH-ORD-YYYY-NNNNNN` to their canonical form.

## Pipeline

`ConsumeStep` → `ResolveInput` → `GenerateCandidates` (blocking keys in one **organization-wide**
blocking index, `infrastructure/index/sql.py`) → `ScoreCandidates` (string and temporal features,
conflicts) → decision → `ApplyDecisions` (survivorship, canonical snapshots, relations,
merge/split transitions) → `SealBatch`.

Decision zones (`AUTO_LINK`, `NEEDS_REVIEW`, `NO_LINK`):

1. a `FATAL` conflict → `NO_LINK`;
2. deterministic tier — the same trusted identifier (`SAME_TRUSTED_IDENTIFIER`) or an exact typed
   reference (`EXACT_TYPED_REFERENCE`) with no reviewable conflict → `AUTO_LINK`; with a reviewable
   conflict → `NEEDS_REVIEW`;
3. otherwise score-based: below the review threshold (7000 bp) → `NO_LINK`; score-based auto-link
   (9000 bp) is **disabled** (`auto_link_enabled = false`, `AUTO_LINK_NOT_PROMOTED`) until a segment is
   promoted by a held-out gold evaluation, so these pairs go to review.

Because the index is shared, a PDF mention of a customer, order or ticket code links to the MongoDB
entity (cross-source linkage). E-mail/phone matches go to review.

## Runtime

* Started from "Điều phối giai đoạn" (`/pipeline/stages`) for a cohort of at least two distinct sources whose M04
  steps succeeded (`StartEntityResolution` in M01). Queue `layer2.m05.entity-resolution.v1` with
  **exactly one worker**: parallel consumers would race lookup-before-add on the index and miss
  cross-source pairs.
* Review: `NEEDS_REVIEW` pairs are review requirements decided on the M05 page
  (`POST /layer2/entity-resolution/reviews/{id}/decision`, `DecideEntityReview`). A re-run honours
  the decisions. An unresolved pair creates no relation.
* Policies, gold fixtures, evaluations and promotions are managed through
  `/layer2/entity-resolution/*`; out-of-scope declarations are persisted (`l2w5_0001`).
* Re-run modes: re-run M05 + M06 from the M06 page (`refresh_entity_resolution`).

## Public surface

`public/v1` (candidates, decisions, entities, members, relations, evaluation, policies, reader) and
`public/v2` (durable batch reader `infrastructure/reader_v2_durable.py`: batch pages, entities,
members, one-hop relations/neighbours across the organization, exact look-ups, review). M05 member
`normalized_output_id` values are digests of an M04 output slice (`NORMALIZED_OUTPUT_SLICE`) and are
joined to M04 by checksum.

## Storage

Batches and snapshots: encrypted object store; metadata, index and reviews:
`layer2_processing.m05_*` (`l2m05_0001`, `l2w3_0001`, `l2w5_0001`). The Layer 5 entity explorer
keeps gzip snapshots under `.runtime/layer2/l5-entity-explorer`.
# L3 graph materialization consumer

The V2 sealed-batch reader admits `L3-M03` as an additive consumer. A graph consumer must
build its endpoint index only from snapshots returned by the same organization, batch ID,
batch version, root checksum and complete cursor walk as each relation. Every source and target
ID must resolve exactly once to a typed snapshot in that sealed batch. Missing, duplicated or
cross-batch endpoints fail closed; consumers must not query private M05 persistence or select a
newer snapshot. This adds no V2 identity or root semantics and preserves existing consumers.
