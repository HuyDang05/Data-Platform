# Layer 2 integration contract registry

> **Historical record of formal status, as of the dates written below** (noted 2026-11-26). A `DRAFT`,
> `BLOCKED` or `PENDING` entry means that formal evidence was not produced, not that the code is missing.
> Current behaviour: [system-overview](../../architecture/system-overview.md). Links to `evidence/`
> folders refer to files removed on 2026-11-24 (read them from git history, commit `aaefcdba`).

This registry covers the L1→L2 bridge and Layer 2 foundation. It is not a ninth module or a
feature spec.

| Contract | Owner | Consumer | Maturity |
| --- | --- | --- | --- |
| `EventEnvelopeV1` / `layer1.source-manifest.published.v1` | L1-M03 | L2-M01 | BASELINE / LOCAL FIXTURE VERIFIED |
| `SourceManifestV1` | L1-M03 | L2-M01/M02/M03 | BASELINE / LOCAL FIXTURE VERIFIED |
| `ConnectorReadReferenceV1` | L1-M03 lifecycle; L1-M02 capability | L2-M02/M03 infrastructure adapters | BASELINE / LOCAL FIXTURE VERIFIED |
| `PublishedAssetV1` | L1-M03 | L2-M02/M03 | BASELINE / LOCAL FIXTURE VERIFIED |
| `AssetReadRequestV1` | L1-M02 | L2-M03 and compatibility readers | BASELINE / LOCAL FIXTURE VERIFIED |
| `StructuredBatchV1` | L1-M02 | compatibility consumers | DEPRECATED FOR NEW M02 READS / LOCAL FIXTURE VERIFIED |
| `StructuredAssetReadRequestV2` / `StructuredBatchV2` | L1-M02 | L2-M02 infrastructure adapter | IMPLEMENTATION BASELINE / LOCAL PRODUCER-CONSUMER VERIFIED / LIVE ATLAS PENDING |
| Drive descriptor/handle/chunk v1 | L1-M02 | L2-M03 | BASELINE / DETERMINISTIC PROVIDER FIXTURE |
| Layer 2 common/context/error/reference contracts v1 | Layer 2 foundation | L2-M01…M08 public boundaries | FOUNDATION / LOCAL VERIFIED |
| Stage/commit/`ArtifactReceiptV1` | Layer 2 boundary | `Layer3ArtifactPortV1` implementations | DEVELOPMENT BASELINE / LOCAL VERIFIED |
| `Layer3ArtifactPortV1` | Layer 2 boundary | L2 module application services | PORT BASELINE / NO PRODUCTION ADAPTER |
| `ManifestIntakeReceiptV1` | L2-M01 | L1 delivery/operations consumers | DRAFT / LOCAL CONTRACT VERIFIED |
| `ProcessingStepCommandV1` | L2-M01 | L2-M02…M08 protocol consumers | DRAFT / LOCAL PROTOCOL FIXTURE VERIFIED |
| `ProcessingStepStatusV1` | L2-M02…M08 | L2-M01 | DRAFT / LOCAL PROTOCOL FIXTURE VERIFIED |
| `WorkflowControlCommandV1` | authorized control surface | L2-M01 | DRAFT / LOCAL CONTRACT VERIFIED |
| `ProcessingRunStatusV1` | L2-M01 | operations/L5 consumers | DRAFT / LOCAL CONTRACT VERIFIED |
| `RawEnvelopeV1` / `RawEnvelopeBatchReferenceV1` | L2-M02 | L2-M04 through the M02 reader | DRAFT / LOCAL CONTRACT AND GOLD FIXTURE VERIFIED |
| `IngestionCheckpointV1` | L2-M02 | L2-M01 recovery and M02 resume | DRAFT / LOCAL CHECKPOINT REDELIVERY VERIFIED |
| `RawEnvelopeBatchReadRequestV1` / `RawEnvelopeBatchReaderV1` | L2-M02 | L2-M04 protocol consumer | DRAFT / LOCAL COMMITTED-ONLY READ VERIFIED |
| `SchemaDriftObservationV1` | L2-M02 | evidence/review consumers | DRAFT / LOCAL VERIFIED |
| Layer 1 immutable file descriptor/handle/chunk v2 | L1-M02 | L2-M03 only | IMPLEMENTATION BASELINE / LOCAL PRODUCER-CONSUMER VERIFIED / LIVE DRIVE PENDING |
| `DocumentVersionV1` / `DocumentElementV1` / `CitationLocatorV1` | L2-M03 | L2-M04 and lineage consumers | IMPLEMENTATION BASELINE / LOCAL CONTRACT+GOLD VERIFIED |
| `ExtractionCheckpointV1` | L2-M03 | L2-M01 recovery and M03 resume | IMPLEMENTATION BASELINE / LOCAL CHECKPOINT+REDELIVERY VERIFIED |
| M03 sealed batch reference/read request/page | L2-M03 | L2-M04 protocol consumer | IMPLEMENTATION BASELINE / LOCAL COMPLETE-ONLY PROTOCOL VERIFIED / M04 OWNER PENDING |
| M02/M03 immutable artifact resolver requests and typed batch references | L2-M02/L2-M03 | L2-M04 | DRAFT / LOCAL OWNER-CONSUMER VERIFIED |
| `NormalizationPolicyV1` / `MappingPolicyV1` / closed normalized values | L2-M04 | M04 runtime and review consumers | DRAFT / LOCAL CONTRACT+GOLD VERIFIED |
| `NormalizedRecordV1` / `NormalizedArtifactV1` / lineage and observations | L2-M04 | L2-M05/M06/M08 | DRAFT / LOCAL DETERMINISTIC VERIFIED |
| `NormalizationCheckpointV1` / normalization batch reader | L2-M04 | L2-M01 recovery and downstream consumers | DRAFT / LOCAL COMPLETE-ONLY VERIFIED |
| M04 generic artifact resolver / `NormalizationBatchReferenceV1` | L2-M04 | L2-M05 | DRAFT / LOCAL OWNER-CONSUMER VERIFIED |
| M05 policy/member/candidate/feature/conflict/decision/entity/relation/transition contracts | L2-M05 | M05 runtime and review tooling | DRAFT / LOCAL DETERMINISTIC VERIFIED |
| M05 checkpoint and sealed resolution batch reader | L2-M05 | L2-M01 recovery, L2-M06, L2-M08 | DRAFT / LOCAL COMPLETE-ONLY VERIFIED |
| M04 normalization/evidence V2 exact readers | L2-M04 | L2-M06/M08 | CANDIDATE / LOCAL OWNER-CONSUMER VERIFIED |
| M05 resolution/member/relation/review V2 exact boundary | L2-M05 | L2-M06/M08 | CANDIDATE / LOCAL OWNER-CONSUMER VERIFIED |
| M01 role-bound input/status V2 | L2-M01 | L2-M06 | CANDIDATE / V1 COMPATIBILITY VERIFIED |
| M06 semantic batch/page/artifact/runtime V1 | L2-M06 | L2-M07/M08/L5 | DRAFT / LOCAL CONTRACT+DETERMINISTIC VERIFIED |
| M08 review intake/outcome V1 | L2-M08 | L2-M05/M06/M07 | CANDIDATE / LOCAL PROTOCOL VERIFIED / M08 RUNTIME PENDING |
| M08 quality/review/manifest/event V1 | L2-M08 | M01/L5/operators | CANDIDATE / LOCAL CONTRACT+RUNTIME VERIFIED |
| M08 owner review outcome/receipt V2 | L2-M08 | L2-M05/M06/M07 | CANDIDATE / LOCAL PRODUCER-CONSUMER VERIFIED |
| Final publication commit/receipt/lifecycle V3 | Layer 2 publication seam | M08/future Layer 3 | CANDIDATE / PRODUCTION-LIKE PLAINTEXT INTEGRITY VERIFIED / REAL LAYER3 BLOCKED |
| M07 chunk/citation/policy/read contracts V1 | L2-M07 | L2-M08/L5/future retrieval | DRAFT / LOCAL CONTRACT+DETERMINISTIC VERIFIED |
| M07 embedding profile/descriptor/result/vector-reference contracts V1 | L2-M07 | L2-M08/artifact port/future Layer 3 | DRAFT / LOCAL FAKE+INTEGRITY VERIFIED / REAL MODEL BLOCKED |
| `StageArtifactRequestV2` / `ArtifactCatalogReferenceV2` | Layer 2 publication seam | M01-M08 application services and operations | CANDIDATE / LOCAL PRODUCER-STORAGE VERIFIED / LIVE S3 PENDING |
| `Layer3HandoffV2` | Layer 2 publication seam | Future real Layer 3 consumer | CANDIDATE / REFERENCE-ONLY CONTRACT VERIFIED / REAL CONSUMER AND M06-M08 LIVE CONFIGURATION PENDING |
| `PublicationAcknowledgementV2` | Future Layer 3 consumer | Layer 2 publication seam | CANDIDATE / LOCAL IDEMPOTENCY VERIFIED / REAL CONSUMER PENDING |
| M04 chunking input `ChunkingInputPageV2` | L2-M04 | L2-M06/M07/M08 | CANDIDATE / REAL DEVELOPMENT RUNS |
| M05 identifier aliases `IdentifierAliasV1`, durable V2 reader (exact look-ups, one-hop relations) | L2-M05 | L2-M06/M08/L5 | CANDIDATE / REAL DEVELOPMENT RUNS |
| M06 `SemanticBatchReader` (views ALL / ACCEPTED_ONLY, bodies and payloads in bulk), review request V2 | L2-M06 | L2-M07/M08/L5 | CANDIDATE / REAL DEVELOPMENT RUNS |
| M01 `RUN_OUTPUT_SET` reference (`public/v1/run_outputs.py`) | L2-M01 | L2-M08 | CANDIDATE / REAL DEVELOPMENT RUNS |
| M08 thesis input `DocumentInputV1` (unit kind DOCUMENT / RECORDS), report, rule results, manifest of exact owner references, published-objects index | L2-M08 | L5, future Layer 3 | CANDIDATE / REAL DEVELOPMENT RUNS / LAYER 3 CONSUMER PENDING |

Layer 2 may import these only from `data_platform.layer1.contracts.v1`. The L5 handoff projection,
Layer 1 repositories/ORM/runtime and Layer 1 tables are not contracts. Live Atlas/Drive acceptance
is pending and is not implied by `BASELINE`.

M02 consumes only the Layer 1 public structured-reader v2 and M01 public step contracts. Its local
content-addressed store is checkpoint infrastructure, not Layer 3. PostgreSQL, real transport and
live Atlas acceptance remain pending, so these entries do not promote CP-L2-01.

`LocalArtifactSinkAdapter` is replaceable checkpoint infrastructure behind
`Layer3ArtifactPortV1`. It is forbidden in the production composition profile and is not a Layer 3
production implementation, catalog, search index or vector-store schema.

The M03 entries are implementation baselines proven by local owner/consumer, recovery, security and
golden-corpus tests. They do not promote CP-L2-01 or CP-L2-02: live Drive, live PostgreSQL, real
transport and production content storage remain separate gates.

The M04 entries are DRAFT contracts with local owner/consumer, deterministic, recovery, security
and bounded-work evidence dated 2026-10-28. They are not published contracts and do not assert live
provider, PostgreSQL, broker, production content storage or downstream M06 acceptance.

The M05 entries are DRAFT contracts with local deterministic, recovery, isolation and synthetic-gold
evidence captured 2026-10-29. The M08 reviewed-outcome oracle is not published. Local adapters and
fixtures do not establish live provider, production persistence/transport/index or M06/M07 acceptance.

The M06 entries add local exact-reader compatibility, deterministic domain/application behavior,
owned `m06_*` persistence metadata, encrypted protected-content references and protocol-only M07/M08
fixtures. They remain DRAFT/CANDIDATE: real provider credentials, approved calibration, live
PostgreSQL/object storage/broker and the owner M08 runtime are external gates.

The 2026-11-06 M08 implementation adds strict V1 quality/review/manifest events, capability-gated
owner V2 and a distinct final-publication V3. Local schema, predecessor compatibility, owner
producer-consumer and production-like decrypted-plaintext receipt checks pass. These rows remain
`CANDIDATE`: live PostgreSQL/broker/object storage and a real Layer 3 V3 consumer are not evidenced.

The M07 entries now have local owner/consumer, deterministic chunking, Unicode citation, security,
cache/vector integrity, recovery and reference-only surface evidence dated 2026-11-06. They remain
DRAFT: the real pinned model, live PostgreSQL/object storage/broker, M08 runtime/final publication
and a production Layer 3 consumer are not verified. No vector index is owned or claimed by M07.

Wave 4 V2 entries are additive and do not change V1 semantics. They remain `CANDIDATE`, not
`STABLE`: live PostgreSQL/S3, provider E2E, a real Layer 3 consumer, full replay/failure evidence
and M06-M08 live configuration/final-publication evidence are missing. Rollback keeps V1 and disables the Wave 4 capability gate;
published V2 metadata is retained for roll-forward migration.

Status reconciliation 2026-11-20: the rows marked "REAL DEVELOPMENT RUNS" are exercised by the
development runtime on the thesis dataset (see `checkpoints.md`). That is not production acceptance;
maturity labels are not promoted to `STABLE`. The thesis M08 workflow publishes the M08 manifest and
does not call the final-publication V3 port.
