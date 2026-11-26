# Layer 1 traceability

> **Historical record of formal status, as of the dates written below** (noted 2026-11-26). A `DRAFT`,
> `BLOCKED` or `PENDING` entry means that formal evidence was not produced, not that the code is missing.
> Current behaviour: [system-overview](../../architecture/system-overview.md). Links to `evidence/`
> folders refer to files removed on 2026-11-24 (read them from git history, commit `aaefcdba`).

Status: **L1-M01 verified; L1-M02 BUSINESS_LOGIC_ONLY verified; L1-M03 module-local implemented;
L1-CP03 remains DRAFT / NOT PASS**.

| Requirements | Contracts | Tasks/code | Tests | Evidence |
| --- | --- | --- | --- | --- |
| L1-M02 BR01/03, AC01-02 | L1-C03, M01 descriptor-reader port, L1-C02 pin | T001-03, T008, T019-20, T033, T036-46 | registry/application and M01 register/create/publish | `evidence/l1-m02-business-logic-gates.md` |
| BR02/04-06/13-14, AC09-12 business portions | L1-C04, ErrorV1, CursorV1, compatibility, L1-C10 | T004-17, T021-25, T034-42, T047-48 | contract, cursor/error, metadata/reader, architecture | same evidence |
| BR07-12, AC03-08 policy portions | M03-owned L1-C05 DRAFT candidate | T024, T026-32, T040 | six-source policy matrix and deterministic PostgreSQL journey | same evidence |
| L1-M03 BR01-05, AC01-04/09 | validation/discovery results, C05 page, observed health, problems v2 | T002-04, T011-14, T027-32, T046-61, T075-78, T097-109 | M03 contract/unit/local integration suites | `evidence/l1-m03-contract-gates.md`; `evidence/l1-m03-domain-application-gates.md` |
| L1-M03 BR06-09/14, AC05-08/14 | manifest, canonical algorithm, safe diff, artefact provenance | T005, T015, T033-45, T052/T060/T062, T078-79/T086, T102 | canonicalization/source/classification/artefact tests | same evidence; PostgreSQL restore remains pending |
| L1-M03 BR10-13, AC06-13 | publication fact, read reference, revoke outcome v2, six events | T006-08, T016-18, T041-44, T054-73, T079-85/T095, T103/T105-08 | publication/reference/delivery/M01 coordination tests | `evidence/l1-m03-postgresql-integration.md`; real race/fault proof pending |
| L1-M03 security/performance NFR | ProblemDetailsV2, sanitization, policy/budget boundaries | T009/T019, T031, T047/T051, T086-91, T098-103 | security/performance local tests | `evidence/l1-m03-security-performance.md`: NOT PASS |
| L1-CP03 | all M03 DRAFT contracts, module composition, `l1m03_0001` | T001-144 | 45 targeted tests plus real migration isolation | `evidence/l1-cp03-postgresql-layer1.md`: DRAFT / NOT PASS |
| CAT-FR-001–007/010–012, CAT-SC-001–004 | ConnectorDefinition/Catalog/CapabilityDecision v1; legacy mapping | T068–T078, T080–T083 | catalog unit/contract, all catalog-only negative actions, M01 direct-command guard, architecture | `evidence/l1-m02-catalog-policy-gates.md` |
| CAT-FR-008 | M01-owned capability consumer port | T077–T078/T081 | source-registry guard and regression suite | same evidence |
| CAT-FR-009, CAT-SC-005 | AssetEligibilityDecisionV1 | T073/T075/T079/T083 | eligibility, data-kind and manifest publication tests | same evidence; CP03 remains NOT PASS |

L1-C05 and all M03-owned public contracts remain DRAFT. Real PostgreSQL concurrency/fault/restore,
reference-environment security/performance, coverage thresholds, full CP03 journey, bootstrap,
deployment, and production activation remain deferred.

| GW-FR-001/010/012/014 | L5-M01 operational composition | main bootstrap, Layer 1 composition, ordered migrations, architecture/process tests | `evidence/l5-m01-operational-composition.md` | PARTIAL OPERATIONAL |
| GW-FR-002/006–009/013 | L5-M01 browser gateway | `src/data_platform/layer5/management_gateway/`; `tests/layer5/` | same evidence | DRAFT / FAIL-CLOSED |
| GW-FR-003–005/011 | M03 durable transition | durable coordinator/store, Celery registration and tests | same evidence | PARTIAL — provider success pending |

## 2026-10-22 multi-connector foundation delta

| Scope | Contract/code | Verification | Honest status |
| --- | --- | --- | --- |
| M01 Drive configuration and credential reference | M01 v1 schema/runtime, encrypted service-account vault | configuration, vault, registration and secret-canary tests | implemented; no runtime claim |
| M02 exact runtime binding | runtime registry and provider-owned factories | exact/fail-closed/architecture tests | MongoDB executable; Drive dev-gated |
| M03 immutable connector snapshot | run value and mapper; neutral management facade | round-trip/retry/projection tests | deterministic evidence only |
| L5 source-create union | OpenAPI discriminator and generated TypeScript | contract parity, API drift and frontend gates | contract synchronized |
| Google Drive provider | `google-drive-metadata` 1.0.0 | injected-client metadata tests only | `BETA`, production `UNAVAILABLE` |

Evidence: `evidence/l1-multi-connector-drive-contract-2026-10-22.md`. CP03-v2 remains NOT PASS.

## 2026-10-24 closure reconciliation

| Scope | Code/test/evidence | Result |
| --- | --- | --- |
| M01 source/config/vault and tenant-safe projections | source-registry suites; management runtime release paths | AUTOMATED PASS; live Atlas restart remains PENDING_EXTERNAL |
| M02 MongoDB/Drive exact-pinned metadata runtimes | runtime registry, MongoDB/Drive adapter and provider-boundary suites | AUTOMATED PASS; Drive production activation remains PENDING_EXTERNAL |
| M03 durable candidate/review/publication/handoff | `l1m03_0002`; release-path, SQL-boundary and security suites | AUTOMATED PASS; live provider/recovery/restore remains PENDING_EXTERNAL |
| L5-M01 gateway and L5-M02 UI | generated API, component/a11y/build and desktop/narrow E2E | AUTOMATED PASS; browser evidence is synthetic |
| Repository gate | `quality` and `verify`: 464 tests, 85.10% branch coverage | PASS on `READY_FOR_FINAL_COMMIT` tree |

Evidence: `evidence/l1-final-release-gate-2026-10-24.md` and
`evidence/l1-recovery-backup-2026-10-24.md`. No row promotes CP03-v2.

## 2026-10-26 L1→L2 contract bridge

| Requirement | Contract/code | Verification | Evidence status |
| --- | --- | --- | --- |
| One canonical publication event | `EventEnvelopeV1`; management outbox producer | shared fixture round-trip; legacy name absent from active source | AUTOMATED LOCAL PASS |
| Canonical manifest/reference/assets | canonical models plus `PublishedAssetV1` | binding validators; shared producer/consumer fixture | AUTOMATED LOCAL PASS |
| MongoDB published collection read | `MongoPublishedAssetReader`; `StructuredBatchV1` | batch/checkpoint/checksum/provenance and mismatch matrix | FIXTURE PASS; LIVE PENDING |
| Drive PDF/DOCX/TXT read | `GoogleDrivePublishedAssetReader`; descriptor/handle/chunk v1 | immutable metadata and ranged-byte fixture | FIXTURE PASS; LIVE PENDING |
| Fail closed and secret safety | `authorize_asset_read`; vault resolution | wrong bindings, revoked/expired, unsupported kind, event payload scan | AUTOMATED LOCAL PASS |
| UI compatibility | management projection adapters | management and Layer 5 regression suites | PENDING FINAL GATE |

This maps only to CP-L2-00 and does not create Layer 2 business orchestration or promote CP03-v2.

