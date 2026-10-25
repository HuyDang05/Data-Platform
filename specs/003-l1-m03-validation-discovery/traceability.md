# Traceability — L1-M03

**Status**: Module-local implementation through T122 is present. Contract/static/targeted tests pass;
coverage and the complete real-environment checkpoint do not.

| Requirements | Design / contract | Planned tests | Required evidence |
| --- | --- | --- | --- |
| BR01, AC01 | `ValidationRun`, command receipt, lease; ValidationResultV1 | state, concurrent claim, crash/replay | run timeline and transition/effect counts |
| BR02–03, AC02–03/12 | validation policy, step model, ObservedHealthV1, ProblemDetailsV2 | pipeline, TLS-before-secret, permission, sanitization | seven-step snapshot, health/error, zero-secret scan |
| BR04, AC04 | discovery request gate and exact snapshots | clock/config/adapter/lifecycle no-mutation tests | stale-age and no-row assertions |
| BR05, AC01/09 | DiscoveryRun/PageReceipt/Checkpoint; TechnicalDiscoveryPageV1 | paging, duplicate/corrupt page, lease recovery, partial/resume | checkpoint/coverage/attempt report |
| BR06–08, AC05/14 | candidate/manifest model; SourceManifestV1; canonical algorithm | property tests across six source types and 100 permutations | seed, canonical bytes/hash, prohibited-read matrix |
| BR09, AC06–08 | classifier and safe diff | INITIAL/NO_CHANGE/CONFIG_ONLY/NON_BREAKING/BREAKING matrix | classified diff fixtures and precedence report |
| BR10, AC06–10/13 | M03PublicationFactV1, public participants, publication receipt | gate, fault injection, rollback, replay, lost response | transaction IDs and before/after row/event counts |
| BR11, AC11–12 | ConnectorReadReferenceV1 | issue/resolve/renew/revoke/expire and audience/tenant races | lifecycle timeline and sanitized resolve samples |
| BR12, AC11/13 | inbox receipt; ReferenceRevokeOutcomeV2 | duplicate/null-config/concurrent renew-revoke | affected IDs/count, outcome, dedupe counts |
| BR13, AC06–13 | EventEnvelopeV1 and transactional outbox | schema, ordering, dispatcher crash/redelivery, consumer dedupe | canonical outbox row and effect counts |
| BR14, AC14 | provenance, retention and artefact checksum | cleanup boundary, recompute, backup/restore | retention audit, restore integrity, fingerprint recompute |
| NFR security | ports, sanitizer, tenant/audience policy | canary, cross-org, egress/DNS/TLS, forbidden operation | zero-occurrence and policy audit |
| NFR performance/resource | streaming page assembly and artefact boundary | latency, volume, page/memory, 32 KiB/1 MiB/10 MiB | benchmark environment and percentile/resource report |
| L1-CP03-v2 | all current-scope public contracts and adapters | independent real NoSQL and unstructured-file UI-to-recovery journeys | complete CP03-v2 bundle and explicit approval |

## Exact implementation and test links

| Requirements | Production code | Executable tests | Outcome |
| --- | --- | --- | --- |
| BR01 / AC01 | `domain/runs.py`; `application/commands/request_validation.py`; `infrastructure/db/run_repository.py` | `unit/validation_discovery/test_runs.py`; `integration/validation_discovery/test_concurrency.py` | local PASS; PostgreSQL races pending |
| BR02–03 / AC02–03 / AC12 | `domain/validation.py`; `domain/evidence.py`; `contracts/v1/health.py`; M02 `infrastructure/postgresql/validation_discovery.py` | `test_validation.py`; `test_evidence.py`; `test_postgresql_validation_discovery.py`; security suite | local PASS; real TLS/canary proof pending |
| BR04–05 / AC04 / AC09 | `domain/discovery.py`; request/execute/resume discovery commands; discovery repository | `test_discovery.py`; `test_paging_and_recovery.py` | deterministic PASS; worker crash recovery pending |
| BR06–08 / AC05 / AC14 | `domain/canonicalization.py`; `domain/manifests.py`; `domain/source_rules/`; artefact store | `test_canonicalization.py`; `test_source_rules.py`; `test_artefacts.py` | local PASS; provider volume/restore pending |
| BR09 / AC06–08 | `domain/classification.py`; `domain/publication.py`; build/publish commands | `test_classification.py`; `test_publication.py` | local PASS |
| BR10 / AC06–10 / AC13 | publication contract, transaction, M01 participant, outbox | `test_publication.py`; `test_m03_coordination.py`; `test_atomicity_and_delivery.py` | unit PASS; real fault injection pending |
| BR11–12 / AC11–13 | reference contract/domain/commands; revoke inbox | `test_artefacts.py`; `test_reference_delivery_retention.py` | local PASS; database races pending |
| BR13 / AC06–13 | event contract; delivery domain; outbox repository/dispatcher | delivery, worker, atomicity tests | local PASS; crash/redelivery pending |
| BR14 / AC14 | retention domain/command; provenance and artefact store | retention/restore and artefact tests | local PASS; database restore pending |
| Security NFR | sanitizer, authorization, safe problem details, query policy | `security/validation_discovery/test_isolation_and_sanitization.py` | NOT PASS in reference environment |
| Performance/resource NFR | bounded pages/budgets/artefacts | `performance/validation_discovery/test_budgets.py` | NOT PASS in reference environment |
| L1-CP03-v2 | guarded production composition; `l1m03_0001` | deterministic suites plus migration inspection | NOT PASS; real dual golden paths and release gates pending |

Paths without a root prefix resolve under `src/data_platform/layer1/validation_discovery/` for code
and `tests/layer1/` for tests. The rows explicitly cover BR01–BR14 and AC01–AC14; detailed task
IDs remain in `tasks.md`.

## Evidence locations

- `integration/layer1/evidence/l1-m03-contract-gates.md`
- `integration/layer1/evidence/l1-m03-domain-application-gates.md`
- `integration/layer1/evidence/l1-m03-postgresql-integration.md`
- `integration/layer1/evidence/l1-m03-security-performance.md`
- `integration/layer1/evidence/l1-cp03-postgresql-layer1.md`

Observed commands, hashes, environments, and limitations are in the five evidence files above.
Skips, xfails, reference-manager paths, PostgreSQL legacy evidence, or manually asserted outcomes do
not satisfy CP03-v2.

## 2026-10-16 operational review convergence

L5 reference-profile tests now exercise separate candidates and manifests, conservative eligibility,
audited HITL decisions, optimistic/idempotent publication, immutable history, restart recovery and a
credential-free Layer 2 handoff for MongoDB and S3 PDF. This is supporting evidence only. T150–T155
remain open until these behaviors are exposed by the canonical M03 application/infrastructure and
proven in the production composition. It does not promote CP03-v2.

## 2026-10-22 provider-neutral snapshot delta

| Requirement | Implementation | Verification | Status |
| --- | --- | --- | --- |
| Frozen connector and adapter identity | `RunSnapshot` / M03 row mapper | persistence round-trip and legacy compatibility tests | PASS |
| Retry/resume determinism | `Layer1ManagementFacade` exact registry resolution | original-snapshot retry test | PASS |
| Provider-native hierarchy | management technical projection | Mongo database/collection/index and Drive root/folder/file unit cases | PASS (deterministic) |
| Actual publication/runtime state | current manifest lookup and registry availability | safe projection/fail-closed tests | PASS |

No live Drive run or CP03-v2 completion is claimed.

## 2026-10-23 durable Drive checkpoint delta

| Requirement | Implementation | Verification | Status |
| --- | --- | --- | --- |
| Credential-free checkpoint | `DriveTraversalCheckpointV1` | round-trip/forbidden-field tests | PASS |
| Save and restart resume | `SqlDriveCheckpointStore`, `Layer1ManagementFacade` | page-save/resume unit journey | PASS |
| Pre-call controls | cancellation/deadline/page/item/byte checks plus adapter depth | cancel-before-call and budget logic tests | PASS |
| Candidate atomicity | save only after complete traversal | partial-timeout test asserts no candidate | PASS |
| Live provider restart/cancel | user-owned Drive environment | `PENDING_EXTERNAL` |

This automated delta does not promote CP03-v2.

## 2026-10-23 durable candidate and provenance delta

| Requirement | Implementation | Verification | Status |
| --- | --- | --- | --- |
| Immutable source/config/run/adapter binding | `ManifestCandidate`; `build_candidate`; SQL mappers | candidate round-trip and exact-binding tests | PASS |
| Eligibility/fact origin/provenance/policy | provider-aware candidate projection | mixed-state and sanitized projection tests | PASS |
| Deterministic structure/checksum | canonical ordered candidate items | repeat-order checksum tests | PASS |
| Five-way diff classification | latest durable candidate comparison | INITIAL/NO_CHANGE/CONFIG_ONLY/NON_BREAKING/BREAKING cases | PASS |
| Valid terminal discovery only | management runtime candidate guard | cancel/expire/partial/invalid no-write tests | PASS |
| Restart persistence and bounded storage | SQL artefacts and restart-safe preview projection | reload/restart and explicit oversize-failure tests | PASS |
| Publication checkpoint | manifest publication and Layer 2 handoff | CP03-v2 | NOT PASS |

Evidence: `integration/layer1/evidence/l1-asset-candidate-model-2026-10-23.md`.

## 2026-10-23 production review/publication/handoff delta

| Requirement | Implementation | Verification | Status |
| --- | --- | --- | --- |
| HITL history and optimistic concurrency | `CandidateReviewRow`; production facade | stale/unresolved/terminal/role tests | AUTOMATED PASS |
| Atomic idempotent publication | M01 participant plus M03 SQL transaction | replay/payload conflict and rollback-oriented tests | AUTOMATED PASS |
| Immutable durable artefacts | `SqlImmutableArtefactStore`; `l1m03_0002` | checksum/dedup/restart-read tests | AUTOMATED PASS |
| Manifest/reference/handoff | manifest, reference, outbox and receipt rows | Layer 2 stub and secret-scan assertions | AUTOMATED PASS |
| Live PostgreSQL migration/backup/restore | deployment database | fresh/upgrade/restore execution | PENDING_EXTERNAL |

Evidence: `integration/layer1/evidence/l1-m03-review-publication-handoff-2026-10-23.md`.

## 2026-10-24 closure status

Durable candidates, mixed eligibility, review concurrency, idempotent publication, immutable
manifest/reference/handoff, restart-safe projections and secret-safe automated paths pass in the
461-test gate. M03 T130–T134 are explicitly classified in `tasks.md`: automated portions pass, the
PostgreSQL golden path is superseded, and real broker/provider/backup-restore proof remains
`PENDING_EXTERNAL`. Evidence: `integration/layer1/evidence/l1-final-release-gate-2026-10-24.md`
and `integration/layer1/evidence/l1-recovery-backup-2026-10-24.md`.
