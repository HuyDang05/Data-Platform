# Traceability — L2-M08 Quality Validation & Review Workflow

**Status**: LOCAL IMPLEMENTATION VERIFIED / EXTERNAL GATES PENDING  
**Sources**: D1 “Thiết kế chi tiết Layer 2”; D2 “Thiết kế chi tiết module 6, 7, 8 cho layer 2”  
**D2 baseline**: `2fd0fd202f44946cb2a4cd0dc6867306e5b13108`

Coverage status trong file này nói về coverage của specification. `PROPOSED` test chưa phải test đã
implement/chạy và không là checkpoint evidence.

## D1 BR/AC mapping

| Source | Spec requirement/scenario | Proposed tests | Dependency / owner | Coverage |
| --- | --- | --- | --- | --- |
| BR01 / AC01–03 | BR01, quality invariants, US-01 | T08-01..03,19 | M08 rule bundle | SPECIFIED / NOT_RUN |
| BR02 / AC01–03 | BR02, QUALITY-1 | T08-01..03,19 | M08 + producer applicability | SPECIFIED / NOT_RUN |
| BR03 / AC01–04 | BR03, US-01 | T08-01..04,19 | M08 rule runtime | SPECIFIED / NOT_RUN |
| BR04 / AC01,02,06 | BR04, score/adjudication invariants | T08-01,02,06,20 | M06/M07 confidence + M08 | SPECIFIED / DEPENDENCY_GATE |
| BR05 / AC01–03 | BR05, US-01 | T08-01..03,19,20 | M08 | SPECIFIED / NOT_RUN |
| BR06 / AC04 | BR06, critic boundary | T08-04 | critic adapter/M08 | SPECIFIED / CONFIG_GATE |
| BR07 / AC02 | BR07, US-02 | T08-02,15,16 | M05/M06/M07 → M08 | SPECIFIED / DEPENDENCY_GATE |
| BR08 / AC05 | BR08, review transitions | T08-05,16 | trusted auth/clock/M08 | SPECIFIED / NOT_RUN |
| BR09 / AC05–07 | BR09, US-03 | T08-05..07,20 | L5/M08/owners | SPECIFIED / DEPENDENCY_GATE |
| BR10 / AC05,07 | BR10, idempotency/stale | T08-05,07,16 | M08 | SPECIFIED / NOT_RUN |
| BR11 / AC06–08 | BR11, owner effect invariant | T08-06..08,17 | M05/M06/M07 owners | SPECIFIED / DEPENDENCY_GATE |
| BR12 / AC08 | BR12, US-03.3 | T08-08 | M01 + M08 | SPECIFIED / DEPENDENCY_GATE |
| BR13 / AC12–14 | BR13, manifest invariants | T08-12..14 | all producers/M08 | SPECIFIED / DEPENDENCY_GATE |
| BR14 / AC09,10 | BR14, US-04 | T08-09,10 | publication V3 bridge | SPECIFIED / REQUIRED_DELTA |
| BR15 / AC11,13 | BR15, US-04/05 | T08-11,13 | M08 DB/outbox | SPECIFIED / NOT_RUN |
| BR16 / AC12 | BR16, US-05.1 | T08-12 | snapshot policy/M08 | SPECIFIED / NOT_RUN |
| BR17 / AC13 | BR17, US-05.2/3 | T08-13,18 | M08/L3/L5 | SPECIFIED / REQUIRED_DELTA |
| BR18 / AC14 | BR18, US-05.4 | T08-11,14 | M01/M08/public readers | SPECIFIED / DEPENDENCY_GATE |

Coverage: **18/18 BR**, **14/14 AC** mapped.

## D1 acceptance criteria

| AC | Given/When/Then outcome | Spec location | Test |
| --- | --- | --- | --- |
| L2-M08-AC01 | 9600 + no blocker + valid acceptance → PASS, compose allowed | US-01.1 | T08-01 |
| L2-M08-AC02 | 8800 → REVIEW_REQUIRED + one deduped task | US-01.2 | T08-02 |
| L2-M08-AC03 | blocking evidence fail wins over high score | US-01.3 | T08-03 |
| L2-M08-AC04 | hallucinated/unbound critic finding discarded | Security/failure | T08-04 |
| L2-M08-AC05 | concurrent reviewer decisions: one commit | US-02.2 | T08-05 |
| L2-M08-AC06 | EDIT creates immutable successor and reevaluation | US-03.1 | T08-06 |
| L2-M08-AC07 | stale target/task/generation does not mutate | US-03.2 | T08-07 |
| L2-M08-AC08 | third content rework blocked/escalated | US-03.3 | T08-08 |
| L2-M08-AC09 | receipt mismatch prevents PUBLISHED | US-04.1 | T08-09 |
| L2-M08-AC10 | lost ack reconciles same publication key | US-04.2 | T08-10 |
| L2-M08-AC11 | outbox crash redelivers same event ID | US-04.3 | T08-11 |
| L2-M08-AC12 | optional partial allowed; required missing denied | US-05.1 | T08-12 |
| L2-M08-AC13 | correction publishes successor then CAS/supersedes | US-05.2 | T08-13 |
| L2-M08-AC14 | complete immutable audit chain | US-05.4 | T08-14 |

## D2 T08 scenarios

| Test | Required assertion | Status |
| --- | --- | --- |
| T08-01 | 9600, no blocker/review, producer accepted → PASS | LOCAL_EXECUTED |
| T08-02 | 8800 and requirement redelivery → exactly one task | LOCAL_EXECUTED |
| T08-03 | 9900 + missing evidence → FAIL, zero publication call | LOCAL_EXECUTED |
| T08-04 | unknown critic refs discarded; proposal does not alter score | LOCAL_EXECUTED |
| T08-05 | concurrent submissions → one decision/outbox, other 409 | LOCAL_SIMULATION / REAL_PG_PENDING |
| T08-06 | EDIT owner successor + closure reevaluation; old machine result retained | LOCAL_EXECUTED |
| T08-07 | stale binding no mutation; same-hash duplicate returns prior receipt | LOCAL_EXECUTED |
| T08-08 | two content cycles; third never enqueued despite new task/artifact IDs | LOCAL_EXECUTED |
| T08-09 | missing/extra/mismatched/wrong-org receipt never publishes | PRODUCTION_LIKE_LOCAL |
| T08-10 | post-commit timeout queries same key; one logical object/manifest | LOCAL_EXECUTED / LIVE_STORE_PENDING |
| T08-11 | crash after DB commit redelivers same event; completion verifies manifest | LOCAL_EXECUTED / LIVE_BROKER_PENDING |
| T08-12 | optional embeddings may be partial; required curated/entity/policy may not | LOCAL_EXECUTED |
| T08-13 | correction V2/head CAS; V1 historical; no lost update | LOCAL_SIMULATION / REAL_PG_PENDING |
| T08-14 | source-to-receipt/manifest audit chain has no orphan | LOCAL_EXECUTED |
| T08-15 | early M05 review resolves without final-node deadlock | LOCAL_EXECUTED |
| T08-16 | lease renew/expiry/due/cancel race uses DB clock/fencing | LOCAL_SIMULATION / REAL_PG_PENDING |
| T08-17 | lost owner receipt is queried; failed effect keeps blocker | LOCAL_EXECUTED |
| T08-18 | revoke deny overlay precedes consumer ack; obsolete generation cannot publish | LOCAL_EXECUTED / LIVE_CONSUMER_PENDING |
| T08-19 | rule ERROR is not PASS/NA; empty required group is not 100% | LOCAL_EXECUTED |
| T08-20 | NEVER cannot be overridden; authorized adjudication retains machine score | LOCAL_EXECUTED |

Coverage: **20/20 T08 mapped and exercised locally**; rows marked real/live pending are not
production evidence.

## QR rule coverage

| Rule | Spec semantics | Primary test/gate |
| --- | --- | --- |
| QR-001 `SCHEMA_VALID` | strict DTO/version/enum/type; blocking NEVER | contract negative tests |
| QR-002 `INPUT_BINDING` | org/version/checksum/generation sealed roots | T08-07/18 |
| QR-003 `EVIDENCE_RESOLVABLE` | locator/excerpt checksum; blocking NEVER | T08-03/14 |
| QR-004 `SUPPORT_AND_CONDITIONS` | support/negation/conditions/time; ambiguity reviewable | T08-02/20 |
| QR-005 `ENTITY_REFERENTIAL_INTEGRITY` | pinned M05 view or receipted successor | T08-06/17 |
| QR-006 `TEMPORAL_POLICY` | approved/effective interval/event-time integrity | producer/quality fixtures |
| QR-007 `ACL_AND_PII` | intersection, no sensitivity drop/leak; NEVER | security suite |
| QR-008 `CHUNK_COVERAGE` | 100% eligible primary intervals/dependencies | M07→M08 contract |
| QR-009 `VECTOR_INTEGRITY` | profile/dimension/dtype/norm/checksum/row map | M07→M08 contract |
| QR-010 `LINEAGE_COMPLETE` | exact source→transformation→artifact roots | T08-14 |
| QR-011 `UNIQUE_EFFECTS` | no unexplained identity/effect/row duplicate | idempotency/concurrency |
| QR-012 `REQUIRED_COMPLETENESS` | required task/group denominator cannot shrink | T08-12/19 |
| QR-013 `CONFIDENCE_ACCEPTANCE` | calibrated producer or valid human successor | T08-01/02/20 |
| QR-014 `TIMELINESS_AND_VALUES` | frozen as-of time, typed range/unit | replay fixtures |
| QR-015 `REVIEW_EFFECTS_COMPLETE` | exact owner receipt + successor + reevaluation | T08-06/17 |
| QR-016 `MANIFEST_RECEIPTS` | exact desired receipt set/head/access; publication phase | T08-09/10/13 |

## D1 NFR classification

| NFR | Classification | M08 interpretation | Owner / evidence gate |
| --- | --- | --- | --- |
| L2-NFR-01 Correctness | APPLICABLE | 100% published manifests pass blockers/exact receipts | M08 final gate |
| L2-NFR-02 Idempotency | APPLICABLE | duplicate decision/task/event/publication effects = 0 | M08 fault tests |
| L2-NFR-03 Recovery | APPLICABLE | resume≤5m; committed review/manifest RPO=0 | M08/M01 integration |
| L2-NFR-04 Structured throughput | PARTIAL_SCOPE | M08 reports/evaluates; 10k record ingestion belongs M02 | M02 + E2E report |
| L2-NFR-05 Document throughput | PARTIAL_SCOPE | M08 consumes metrics; parsing rate M03, OCR deferred | M03/deferred OCR |
| L2-NFR-06 Status API latency | APPLICABLE | review/quality/manifest status P95≤500ms, P99≤1000ms/100 concurrent | L5/M08 performance |
| L2-NFR-07 Scalability | PARTIAL_SCOPE | measure M08 workers 1→4≥2.5x only independent workload | M01/M08 perf env |
| L2-NFR-08 Bounded memory | APPLICABLE | paged rules/receipts/manifests; no whole payload in event/status | M08 resource tests |
| L2-NFR-09 Availability boundary | PARTIAL_SCOPE | durable effects survive workers; 99.5% API is L5/shared gate | L5/platform |
| L2-NFR-10 Security | APPLICABLE | zero secret/body/unmasked restricted PII in logs/events/errors | security release gate |
| L2-NFR-11 Least privilege | APPLICABLE | distinct reviewer/operator/writer identities; negative auth 100% | auth/security suite |
| L2-NFR-12 Evidence coverage | APPLICABLE | every published entity/claim/chunk/assessment has valid evidence | QR-003/04/08 |
| L2-NFR-13 Lineage coverage | APPLICABLE | every manifest entry resolves source/run/step/processor/checksum | QR-010/T08-14 |
| L2-NFR-14 Reproducibility | APPLICABLE | deterministic report/manifest hashes 100%; model metadata retained | replay gate |
| L2-NFR-15 Contract compatibility | APPLICABLE | strict V1/V2/V3 compatibility and major-version policy | contract CI |
| L2-NFR-16 Observability | APPLICABLE | correlation/trace/run IDs, sanitized bounded labels | observability gate |
| L2-NFR-17 Auditability | APPLICABLE | review/publish/revoke actor/reason/version/time immutable | T08-14/18 |
| L2-NFR-18 Maintainability | APPLICABLE | domain/application no framework/ORM/SDK/private import | architecture CI |
| L2-NFR-19 Testability | APPLICABLE | port fakes/contracts; BR/AC/NFR/test orphan=0 | CI traceability |
| L2-NFR-20 Privacy minimization | APPLICABLE | minimum protected evidence/critic context; scoped retention | security/critic tests |
| L2-NFR-21 Cost control | APPLICABLE | shared critic call/token/cost budgets and usage report | critic/config gate |
| L2-NFR-22 Data integrity | APPLICABLE | SHA-256 mismatch quarantines, never network retry | receipt/integrity tests |
| L2-NFR-23 Error accessibility | APPLICABLE | stable Problem Details/code/retryability/version conflicts | API contract tests |
| L2-NFR-24 Retention/cleanup | APPLICABLE | reference pins, dry-run/audit; no arbitrary TTL deletion | retention/lifecycle gate |

NFR coverage: **24/24 classified** — 20 APPLICABLE, 4 PARTIAL_SCOPE, 0 omitted.

## Source-section coverage

| Source anchor | Covered decisions |
| --- | --- |
| D1 L2-M08 BR01..18 / AC01..14 | functional requirements and acceptance scenarios |
| D1 section 6 NFR01..24 | measurable quality/security/recovery/performance classification |
| D1 section 18 | post-Layer-1 scope and eight-module/final-publication boundary |
| D2 sections 1–3 | immutable bindings, evidence/access, owner/public-contract deltas |
| D2 section 6.1–6.11 | review intake, rules, scoring, critic, decisions, manifest/publication/lifecycle |
| D2 section 7 | trusted auth, management v2, event/API semantics, Layer 5 ownership |
| D2 8.1/8.4/8.5 | synthetic fixtures, T08-01..20, integration/recovery/NFR evidence |
| D2 sections 9–11 | locked constraints, sequencing and DoD/deferred boundaries |

## Implementation and evidence mapping — 2026-11-06

| Requirement family | Implementation | Executed verification | Status |
| --- | --- | --- | --- |
| BR01–06 / AC01–04 / T08-01..04,19,20 / QR-001..016 | `domain/rules.py`, `results.py`, `scoring.py`, `quality.py`, `quality_rules.py`, `critic.py` | quality formula/rules/critic unit tests and strict contracts | LOCAL PASS |
| BR07–12 / AC05–08 / T08-05..08,15..17 | review requirement/task/decision/effect/wait/rework domain and owner/M01 application bridges | review/effect/wait/rework unit and integration tests | LOCAL PASS; real PostgreSQL race pending |
| BR13–18 / AC09–14 / T08-09..14,18 | manifest/partial/publication/lifecycle/revoke/retention domain, V3 adapter and outbox recovery | publication unit/integration, security and CP-L2-04 candidate test | LOCAL PASS; live storage/Layer3 pending |
| NFR01–03,08,10–24 | exact hashing/receipts, idempotency, bounded events, trusted auth, architecture and recovery | focused Ruff, strict mypy, 56-test M08 suite and architecture gate | LOCAL VERIFIED / scoped |
| NFR04–07,09 | throughput, API concurrency, scaling and availability | 1001-receipt pagination smoke only | PARTIAL; full load/SLO/1→4 pending |

Detailed command results and classification are recorded in
`integration/layer2/evidence/l2-m08-quality-review-publication-2026-11-06.md`. No real PostgreSQL,
live broker/object store or Layer 3 result is inferred from the local deterministic suite.

## Summary

- BR: **18/18 mapped**.
- AC: **14/14 mapped**.
- T08: **20/20 mapped**; deterministic local assertions executed, with real PostgreSQL/live
  infrastructure variants still pending.
- QR: **16/16 specified**.
- NFR: **24/24 classified**.
- Local implementation/contract/domain/application/surface evidence is present. Real PostgreSQL,
  live transports, full performance/chaos and future Layer 3 evidence remain future gates.

## P7 final validation evidence - 2026-11-08

| Gate | Evidence | Status |
| --- | --- | --- |
| deterministic recovery/publication/auth | focused 22 passed, 1 PostgreSQL skip; security marker 30 passed | LOCAL VERIFIED |
| whole repository behavior | 1011 passed, 6 skipped | FUNCTIONAL PASS |
| branch coverage | 78.46% vs unchanged 85% threshold | FAIL |
| real PostgreSQL/broker/process recovery | guarded harness exists; isolated URL and Docker daemon absent | BLOCKED |
| encrypted object-store topology | local encrypted bridge tested; no isolated S3-compatible service in Compose | LOCAL ONLY / BLOCKED LIVE |
| browser/public UI journey | component/API gates pass; no browser surface | BLOCKED |
| NFR06/07/09 load/scale/availability | 1001-receipt pagination test passes; 100 concurrent, 1-to-4 workers and chaos not run | DEFERRED |

P7 does not promote CP-L2-04 or claim live/production readiness. The operational evidence and exit
conditions are recorded in `integration/layer2/evidence/system-completion/P7.md`.

## P3 integration delta — 2026-11-08

| Requirement | Implementation and verification | Status |
| --- | --- | --- |
| Trusted review identity / NFR10–11 | Existing opaque bearer policy installs a server-owned tenant, roles and scopes; browser identity/role headers are ignored; integrated HTTP test covers the real middleware | LOCAL VERIFIED |
| BR07–10 lease/decision/idempotency | Management V2 invokes the durable command service and returns committed task/effect state; restart, duplicate, hash conflict and stale tests execute | LOCAL SQL VERIFIED |
| BR11 owner effect | Exact `ReviewOutcomeV2` is durable in outbox; public owner port dispatch and exact receipt reconciliation are tested once-only | IMPLEMENTED / LOCAL PORT VERIFIED |
| BR12 rework lineage | Root-target cycle state is persisted in the M08 UoW; the third content cycle is rejected across successor task IDs and engine restart | LOCAL SQL VERIFIED |
| Authorized readers / NFR08/20 | Cursor-bounded list, exact task detail and redacted evidence metadata preview read through the M08 owner UoW | LOCAL VERIFIED |
| Live owner successor and M01 resume | Concrete deployable M05/M06/M07 V2 apply/query handlers and broker registration are absent from current runtime bindings | BLOCKED CONFIGURATION/OWNER ADAPTER |
| Real PostgreSQL races/restart | Harness-level SQLite evidence exists; isolated PostgreSQL URL and broker-backed owner runtime were not supplied | BLOCKED INFRASTRUCTURE |

## P4 final-publication delta — 2026-11-08

| Requirement | Implementation and verification | Status |
| --- | --- | --- |
| QR-001..015 actual machine gate | Complete/unique evidence-backed content results; ERROR remains a technical failure | LOCAL VERIFIED |
| Required/optional manifest closure | Snapshot/input/policy/applicability roots, accepted entries, omission policy and retention pins checked before intent | LOCAL VERIFIED |
| QR-016 / V3 receipts | Encrypted durable bridge reopens plaintext and verifies exact org/key/manifest/identity/checksum/size set | DURABLE BRIDGE VERIFIED |
| Intent/head transaction | Stable key, external commit outside SQL, exact receipts, generation/cancel check, head CAS and completion outbox | LOCAL SQL VERIFIED |
| Reconcile/revoke/visibility | Real commands replace fixed responses; published head is authoritative and REVOKED immediately denies reads | LOCAL VERIFIED |
| Real broker/PostgreSQL races | Worker registration, timeout/process restart and concurrent head/cancel execution require isolated infrastructure | BLOCKED INFRASTRUCTURE |
