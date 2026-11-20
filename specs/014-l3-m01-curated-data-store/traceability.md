# Traceability: L3-M01 — Curated Data Store

**Status**: AS-BUILT DRAFT — local implementation verified; CP03 BLOCKED
**Checkpoint**: L3-CP03

## 1. Entry gates and dependencies

| Gate | Required evidence before CP03 | Owner |
| --- | --- | --- |
| L3-CP00 | PostgreSQL capability/version, schema/role/migration smoke, secret-safe configuration | Platform/Layer 3 foundation |
| L3-CP01 | Runtime-wired M08 manifest V2 route; additive L3 consumers for M04/M05/M06; producer-consumer checksums | Layer 2 owners |
| L3-CP02 | L3-M04 registry, exact route, reference validation, durable page checkpoint, completed receipt and monotonic head | L3-M04 |
| L3-CP03 | M01 contracts/domain/persistence/current projection/reads/security/replay/performance | L3-M01 |

CP03 cannot be promoted by M01-only fakes when CP00–CP02 real prerequisites are absent.

## 2. Functional requirement matrix

| Requirement | Design/source target | Test target | Acceptance/evidence |
| --- | --- | --- | --- |
| L3-M01-BR01 field-state fidelity | `domain/fields.py`, record/document versions; write schema field union | unit seven-state round trip; M04 producer-consumer contract | AC01; serialized equality and no state→NULL loss |
| L3-M01-BR02 stable typed identity | `domain/identities.py`; entity identity/version/member/relation tables | unit identity/version; E2E customer/orders/tickets + PDF mention | AC02, AC04, AC10; stable ID/duplicate counts |
| L3-M01-BR03 accepted facts only | semantic fact constraints; M06 accepted-only adapter | negative rejected/pending/omission contract and E2E v1→v2 | AC03; rejected/pending curated count = 0 |
| L3-M01-BR04 immutable exact materialization | artifact/page receipt/integrity policy; `WriteCuratedPage` | checksum/tenant/idempotency/conflict tests | AC06, AC07; prior row unchanged, duplicate=0 |
| L3-M01-BR05 membership current view | membership/current projection; visibility schema | version/CAS/revoke/shared-entity tests | AC02, AC05, AC12; current/history count diff |
| L3-M01-BR06 bounded resumable writes | write-page use case, bulk repository, local page receipt | crash after commit/before checkpoint; no-N+1/performance | AC06, AC12; same final roots/counts |
| L3-M01-BR07 authorized read boundary | read schema, authorization policy, safe projections/grants | current/pinned/cursor tests; cross-tenant/role/PII negatives | AC09, AC11; deny matrix and grant evidence |
| L3-M01-BR08 evidence/reference integrity | reference-validation port/binding table | missing/cross-tenant/nonexistent reference tests | AC08, AC10, AC12; broken current reference count=0 |

## 3. Acceptance criterion matrix

| AC | Scenario | Primary test target | Evidence artifact |
| --- | --- | --- | --- |
| L3-M01-AC01 | Seven states, nested values, empty subtype, classification/evidence | `tests/layer3/unit/curated_store/test_field_states.py` | CP03 field-state fixture diff/root |
| L3-M01-AC02 | Two manifests, one stable entity, two memberships | `test_identity_and_membership.py` + CP03 E2E | identity/version/membership counts |
| L3-M01-AC03 | PARTIAL v1, approved successor v2, rejected candidate | M06 contract + `test_cp03_curated_store.py` | manifest/fact/omission diff |
| L3-M01-AC04 | Customer with multiple orders/tickets and exact relations | entity contract + CP03 E2E | redacted IDs/relation/evidence roots |
| L3-M01-AC05 | v1→v2 current switch, historical retention, shared identity | visibility unit/integration + CP03 E2E | before/after current/history counts |
| L3-M01-AC06 | Crash after page commit; replay/resync | `test_page_recovery.py` + fault injection | duplicate=0, equal roots/counts |
| L3-M01-AC07 | Wrong tenant/checksum and identity-version conflict | write contract/security/integration | safe errors and unchanged row hash |
| L3-M01-AC08 | Missing/cross-tenant/unresolved evidence/source | reference-validation contract/security | rejection/quarantine result; no current row |
| L3-M01-AC09 | Authorized current/pinned paged reads | read contract/application/integration | stable cursor pages and visibility binding |
| L3-M01-AC10 | PDF reading order/citation and Mongo entity link | document contract + CP03 PDF scenario | locator/text/reference roots |
| L3-M01-AC11 | Cross-tenant/role/PII negative permission | security/grant tests | 100% deny matrix; leakage scan=0 |
| L3-M01-AC12 | Per-group counts/roots before completed receipt | write result + M04 consumer contract | reconciliation report and receipt binding |

## 4. NFR matrix

| NFR | Verification | Required evidence |
| --- | --- | --- |
| L3-M01-NFR01 bounded work | 100–500 page tests, query counter/no-N+1, bounded-memory run | page config, query count, peak memory |
| L3-M01-NFR02 replay correctness | repeated exact page/manifest and crash resume | duplicate logical effects = 0; identical roots |
| L3-M01-NFR03 integrity/lineage | checksum and reference coverage query | verified/current denominators and 100% coverage |
| L3-M01-NFR04 PoC throughput | Quang Huy Mongo/file runs after readers ready | total/queue/read/write/verify median+p95 with environment |
| L3-M01-NFR05 queryability | measured plans for accepted lookup paths | sanitized EXPLAIN plans, scanned rows and latency |
| L3-M01-NFR06 security | tenant/role/PII/secret negative suite | 100% pass; leakage count zero |
| L3-M01-NFR07 recoverability | failure after each page transaction boundary | recovery cursor, equal final state, receipt not premature |

## 5. Cross-layer invariant coverage

| Invariant | Enforcement/test |
| --- | --- |
| L3-BR-X01/X06 eligible published content only | M08/M04 route contract; omission/rejected/revoked negative tests |
| L3-BR-X02/X04 exact pin/idempotency/conflict | strict write envelope, unique page receipt, checksum conflict test |
| L3-BR-X03/X11 no content mutation/source copy | owner payload equality, schema scan forbidding raw/source bodies |
| L3-BR-X05/X07 receipt before current/membership atomicity | visibility contract `receipt_state=COMPLETED`, transaction/CAS tests |
| L3-BR-X08 lineage | reference validation receipt and 100% current coverage query |
| L3-BR-X09 public boundaries only | architecture checker and forbidden-import fixtures |
| L3-BR-X10 L2 independent of L3 | capability-off Layer 2 publication regression test |

## 6. Contract compatibility coverage

| Boundary | Positive test | Negative/compatibility test |
| --- | --- | --- |
| M08→M04 route | exact published/superseded audit read | unknown version, wrong tenant/checksum, revoked current exclusion |
| M04→M01 | exact batch/page/field/document mapping | unauthorized consumer, wrong root, missing classification/locator |
| M05→M01 | exact snapshot/member/relation mapping | wrong tenant/root, missing endpoint/evidence, unsupported entity type |
| M06→M01 | accepted-only artifact/body/value mapping | rejected/review-pending/superseded, missing evidence/review basis |
| M04→M01 visibility | completed receipt + monotonic head | non-completed receipt, stale projection, lower head, checksum mismatch |
| M01→L4 read | allowed current/pinned query | tenant/cursor/visibility/purpose/role mismatch and raw-table grant denial |

## 7. As-built implementation-to-evidence map

| Layer | Implemented files | Evidence |
| --- | --- | --- |
| Public contracts | `src/data_platform/layer3/curated_store/public/v1/*` | strict schema/serialization/compatibility tests |
| Domain | `domain/{artifacts,fields,identities,membership,integrity,errors}.py` | unit transition/canonicalization/property examples |
| Application | `application/commands/*`, `application/queries/*`, authorization | use-case tests with deterministic fakes |
| Ports | `ports/{repositories,reference_validation,audit}.py` | protocol fixtures; no infrastructure imports |
| Infrastructure | `infrastructure/db/*`, M01 migrations | fresh/repeat migration, grants, integration and plans |
| Composition | `curated_store/composition.py`, Layer 3 materialization | producer-consumer E2E, capability-off regression |
| Security | roles/safe projections/sanitization | negative matrix and secret/PII scan |
| Checkpoint | `tests/layer3/e2e/checkpoints/test_cp03_curated_store.py` | `integration/layer3/evidence/CP03/` exact commit pack |

## 8. Evidence completion rule

Each row is complete only when it links an exact commit, environment/fixture, command, result and
remaining external acceptance. Local fake, skipped integration, design artifact or passing unit test
alone cannot promote CP03. Failed performance targets remain explicit quantitative blockers while
correctness/security gates stay intact.

## 9. Exact requirement links (2026-11-20)

| Requirement | Implementation | Tests | Evidence/status |
| --- | --- | --- | --- |
| BR01 / AC01 | `domain/fields.py`, `public/v1/write.py` | `test_field_states.py`, M04 curated-reader contract | `counts-and-roots.md`; local PASS |
| BR02 / AC02, AC04, AC10 | `domain/identities.py`, SQL object/membership tables | `test_identity_and_membership.py`, CP03 E2E | counts/roots; local PASS |
| BR03 / AC03 | accepted-only `SemanticFactV1`, M06 adapter | semantic fact unit/contract plus CP03 E2E | rejected count excluded; local PASS |
| BR04 / AC06, AC07 | `integrity.py`, `WriteCuratedPage`, repository unique keys | integrity, repository, recovery and E2E conflict tests | duplicate=0; PostgreSQL lane BLOCKED |
| BR05 / AC02, AC05, AC12 | `membership.py`, `ApplyVisibility`, projections | visibility unit/current-projection/E2E | v1 historical/v2 current; L3-M04 BLOCKED |
| BR06 / AC06, AC12 | page receipts, transaction and replay | `test_page_recovery.py`, benchmark | stable root/count; local PASS |
| BR07 / AC09, AC11 | authorization, cursor codec, read projection, role DDL | read/authorization/security tests | `security.md`; live grants BLOCKED |
| BR08 / AC08, AC10, AC12 | reference-validation port and bindings | tenant/reference security, contracts, E2E PDF | local PASS; L3-M04 live resolver BLOCKED |
| NFR01 | bounded bulk repository | 100/500 benchmark | `performance.md`; local PASS |
| NFR02 | replay resolution | write/recovery/E2E | zero duplicate local PASS |
| NFR03 | checksum/reference bindings | contract/repository/security tests | local PASS; production coverage query BLOCKED |
| NFR04 | worker and bulk write path | local benchmark only | full PoC volume BLOCKED |
| NFR05 | tenant/manifest/state indexes | local SQLite plan | PostgreSQL plan BLOCKED |
| NFR06 | fail-closed authorization and safe audit/error shapes | security and architecture suites | local PASS; DB grants BLOCKED |
| NFR07 | atomic commit plus idempotent replay | crash injection | local PASS |

Evidence files are under `integration/layer3/evidence/CP03/`. The workspace base revision is
`4ffec4c404de9233f8d88182b7d67c831ba16174`; because changes are uncommitted, it is not an immutable
implementation revision and CP03 remains BLOCKED.
