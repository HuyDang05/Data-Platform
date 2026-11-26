# Layer 2 pre-implementation traceability

> **Historical record of formal status, as of the dates written below** (noted 2026-11-26). A `DRAFT`,
> `BLOCKED` or `PENDING` entry means that formal evidence was not produced, not that the code is missing.
> Current behaviour: [system-overview](../../architecture/system-overview.md). Links to `evidence/`
> folders refer to files removed on 2026-11-24 (read them from git history, commit `aaefcdba`).

| Gate requirement | Owner artifact | Verification | Status |
| --- | --- | --- | --- |
| Canonical manifest event | Layer 1 `EventEnvelopeV1` producer | source scan, contract fixture, outbox test | PASS |
| Canonical payload | existing manifest/reference plus `PublishedAssetV1` | Pydantic and JSON Schema round-trip | PASS |
| Producer/consumer agreement | two role descriptors point to one fixture | fixture parity test | PASS |
| Duplicate delivery identity | envelope `event_id` | stable duplicate-key fixture assertion | PASS FOR CONTRACT; M01 inbox deferred |
| MongoDB read | asset-read v1 | deterministic structured batch test | PASS FOR FIXTURE; LIVE PENDING |
| Drive read | asset-read v1 | immutable descriptor and byte-range test | PASS FOR FIXTURE; LIVE PENDING |
| Negative matrix | asset-read authorization | wrong binding, inactive reference, unsupported kind | PASS |
| UI compatibility | L5 management projection | Python Layer 5 tests plus frontend test/lint/build | PASS |

## Foundation traceability

| Requirement | Owner artifact | Verification | Status |
| --- | --- | --- | --- |
| Importable package and eight ownership boundaries | `src/data_platform/layer2` | package/shape architecture tests | PASS |
| Dependency direction | `scripts/check_architecture.py` | positive and negative synthetic fixtures | PASS |
| Independent migration namespace | `alembic-layer2.ini`, `migrations/layer2` | namespace/revision-free test | PASS |
| Common technical contracts | `layer2.contracts.v1` | immutable Pydantic contract tests | PASS |
| Replaceable Layer 3 development boundary | `Layer3ArtifactPortV1` and local adapter | stage/commit/idempotency tests | PASS LOCAL ONLY |
| Shared MongoDB/Drive gold corpus | `integration/layer2/fixtures/gold-v1` | byte/document checksum/readability tests | PASS |
| Global runtime remains unwired | `src/data_platform/bootstrap.py` | source architecture assertion | PASS |

## L2-M01 implementation traceability

| Requirement area | Owner artifact | Verification | Status |
| --- | --- | --- | --- |
| Canonical intake and dedupe | `processing_workflow.application.commands.consume_manifest` | contract/unit/CP-L2-01 local tests | PASS LOCAL |
| Immutable route snapshot | `processing_workflow.domain.snapshots` | MongoDB/Drive DAG and policy-stability tests | PASS LOCAL |
| Run/step control and recovery | `processing_workflow.domain.runs`, `steps` and application commands | state, replay, lease/fence tests | PASS LOCAL |
| Reference-only command/status boundary | `processing_workflow.public.v1` | schema drift, prohibited-content and protocol-consumer tests | DRAFT / PASS LOCAL |
| Durable persistence | `layer2_processing.m01_*` migration and DB adapters | metadata, offline DDL and local UoW tests | PARTIAL — LIVE POSTGRES PENDING |
| Runtime activation | module-local composition/registration | capability and no-global-mount tests | CLOSED BY DESIGN |

Detailed evidence is in
`integration/layer2/evidence/cp-l2-01-processing-orchestrator-2026-10-26.md`. M01 is implemented
for local deterministic verification, but CP-L2-01 remains in progress until the PostgreSQL and
real transport blockers recorded there are closed.

## L2-M02 implementation traceability

| Requirement area | Owner artifact | Verification | Status |
| --- | --- | --- | --- |
| Published MongoDB read | Layer 1 structured-reader v2/current authorization | L1/M02 compatibility suite | PASS LOCAL; ATLAS PENDING |
| Lossless raw envelopes | `database_api_mcp_ingestion.domain`, `public.v1` | BSON/unit/contract/gold tests | PASS LOCAL |
| Intake/dedupe/checkpoint | M02 application/session/persistence ports | unit, recovery and M01 checkpoint tests | PASS LOCAL |
| Committed batch handoff | `RawEnvelopeBatchReaderV1` | M04 protocol consumer and content visibility tests | PASS LOCAL; M04 NOT IMPLEMENTED |
| SQL persistence | `layer2_processing.m02_*`, `l2m02_0001` | metadata/local UoW tests | PARTIAL — LIVE POSTGRES PENDING |
| Status transport | reference-only serializer/outbox | deterministic messaging tests | PARTIAL — REAL TRANSPORT PENDING |
| Runtime activation | M02 composition/registration | capability/no-global-mount tests | CLOSED BY DESIGN |

Evidence is recorded in `evidence/cp-l2-01-m02-nosql-ingestion-2026-10-26.md` and its Layer 1/M01
addenda. CP-L2-01 remains in progress; no M04 normalization behavior or Layer 3 production storage
is claimed.

## L2-M03 implementation traceability

| Requirement area | Owner artifact | Verification | Status |
| --- | --- | --- | --- |
| M01 command and exact Drive binding | `document_extraction.application.commands.consume_step`; Layer 1 file-reader v2 | contract compatibility, binding matrix, 100-delivery dedupe | PASS LOCAL; LIVE DRIVE PENDING |
| Deterministic PDF/DOCX/TXT routing | `route_file`, immutable policy and parser registry | MIME/signature/extension conflict and unsupported-format tests | PASS LOCAL |
| Structural document/citation output | `document_extraction.domain` and `public.v1` | three golden fixtures, stable identifiers/order/checksums | PASS LOCAL |
| Checkpoint/resume and complete-only visibility | M03 session/raw/unit/root domains and UoW ports | crash, timeout, redelivery, checkpoint and sealed-reader tests | PASS LOCAL; LIVE POSTGRES PENDING |
| Parser/file safety | infrastructure parsers and child runner | encrypted/corrupt/ZIP/XML/encoding/prompt/bound tests | PASS LOCAL |
| M03→M04 boundary | `DocumentExtractionBatchReaderV1` | sealed-root protocol consumer with citation/provenance preservation | PASS M03 BOUNDARY; M04/CP-L2-02 PENDING |
| Runtime activation | M03 module composition/registration | capability/local-vs-production/no-global-mount tests | CLOSED BY DESIGN |

M03 owns content verification, structural extraction, parser provenance and extraction checkpoints.
M04 owns cleaning/normalization; M06 owns semantic enrichment and must trace through M04 to M03
citations. M03 does not infer business meaning, call an LLM or write a production Layer 3 artifact.
Detailed per-requirement mapping is in
`../../specs/008-l2-m03-document-content-extraction/traceability.md`; dated evidence is in
`evidence/cp-l2-01-m03-document-extraction-2026-10-27.md` and
`evidence/cp-l2-02-m03-boundary-2026-10-27.md`.

## L2-M04 implementation traceability

| Requirement area | Owner artifact | Verification | Status |
| --- | --- | --- | --- |
| Exact M02/M03 input and policy binding | owner resolvers, M04 ports/catalog | contract mutation and adapter tests | PASS LOCAL; LIVE PROVIDERS PENDING |
| Deterministic representation normalization | M04 domain and pinned adapters | golden unit vectors and checksum tests | PASS LOCAL |
| Closed states and mapping drift | M04 public/domain contracts | exhaustive state, enum and observation tests | PASS LOCAL |
| Record/document output and provenance | outputs, lineage and citation evidence | contract/unit/local CP-L2-02 scenarios | PASS LOCAL; DOWNSTREAM LIVE ACCEPTANCE PENDING |
| Checkpoint, replay and complete-only reads | session/UoW/content/reader boundaries | recovery, redelivery, visibility and 100-delivery tests | PASS LOCAL; LIVE POSTGRES PENDING |
| Safety and ownership | metadata models and module boundaries | security/performance/architecture gates | PASS LOCAL |
| Runtime activation | M04 composition and worker registration | capability/no-global-mount tests | CLOSED BY DESIGN |

Detailed mapping is in `../../specs/009-data-cleaning-normalization/traceability.md`; dated evidence
is in `evidence/l2-m04-data-cleaning-normalization-2026-10-28.md` and
`evidence/wave2-m04-policy-normalization-2026-11-02.md`. CP-L2-01 and CP-L2-02 remain in
progress; fixture-only results are not live acceptance.

## L2-M05 implementation traceability

| Requirement area | Owner artifact | Verification | Status |
| --- | --- | --- | --- |
| Exact M04 input and immutable policy binding | M04 resolver, M05 upstream/policy ports | contract mutation and adapter tests | PASS LOCAL |
| Bounded candidates, features, conflicts and decisions | M05 domain/matching | golden vectors, threshold boundaries and replay tests | PASS LOCAL |
| Entity snapshots, relations and explicit transitions | M05 entity/transition domains | conservation, survivorship and supersession tests | PASS LOCAL |
| Checkpoint, dedupe and complete-only batch | M05 application/persistence/reader | recovery, CAS, sealed-reference and e2e tests | PASS LOCAL |
| Isolation, payload exclusion and bounded work | safe metadata/index/content boundaries | security, performance and architecture tests | PASS LOCAL |
| Gold evaluation and promotion | deterministic evaluator | disjoint split/count/checksum tests | SYNTHETIC LOCAL ONLY |
| Runtime activation and review | composition/capability gate | no-global-mount and closed-gate tests | CLOSED BY DESIGN |

Detailed mapping is in `../../specs/010-entity-resolution-linkage/traceability.md`; evidence is in
`evidence/l2-m05-entity-resolution-2026-10-28.md`. CP-L2-03 is only in progress; M06/M07, M08
publication, approved gold calibration and production/live gates remain open.

## Wave 4 productionization traceability

| Requirement | Implementation | Evidence | Status |
| --- | --- | --- | --- |
| Fail-fast production-like profile | typed settings, bootstrap and composition gates | settings + architecture tests | PASS LOCAL |
| Shared encrypted content | object-store adapters and AES-GCM envelope cipher | unit/integration round trip and tamper tests | PASS LOCAL; LIVE S3 PENDING |
| Persistent M05 index | SQL blocking index plus organization HMAC provider | M05 tests and composition guard | PASS LOCAL; LIVE POSTGRES PENDING |
| Atomic business publication | SQL catalog CAS + catalog/outbox transaction | publication integration tests | PASS LOCAL |
| Reconciliation/recovery | bounded missing/corrupt/orphan/stuck scan | deterministic integration tests | PASS LOCAL; FULL CHAOS PENDING |
| Retention and backup | retention candidates, manifest and decrypt/read drill | local integration fixture | PASS LOCAL; EXTERNAL DR PENDING |
| Layer 3 handoff | V2 reference-only handoff and acknowledgement | contract/local idempotency tests | CANDIDATE; REAL CONSUMER PENDING |
| Final publication gate | M01-M08 completeness gate | lifecycle tests and UI warning | PASS LOCAL; BLOCKED M06-M08 |
| Management operations | health/catalog/reconcile/backup API and React page | typecheck/lint/tests | PASS LOCAL |
| Atlas/Drive E2E | dedicated credential-gated runbook | no credentials supplied | PENDING |
| Load/soak/chaos | bounded deterministic recovery only | no thesis-scale report | PENDING |
