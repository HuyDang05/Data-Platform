# Traceability: L4-M01 Unified Data & Knowledge Access API

Status on 2026-11-23: CP00 `ACCEPTED_LOCAL`; CP01 `LOCAL_CANDIDATE_PASS;
INTEGRATION_BLOCKED`. T095 and T096 are evidence. T097 (CP02) and T098 (CP06) remain pending and
cannot be inferred from local fakes.

| Requirement | Planned code owner/path | Test class | Evidence/checkpoint | Initial status |
| --- | --- | --- | --- | --- |
| FR01-FR02 | `public/v1/query.py`, `domain/limits.py`, REST adapter | contract, boundary, fuzz | CP00/CP01 | PLANNED |
| FR03 | identity port/adapter, execute use case | security identity/tenant matrix | CP01 | BLOCKED_UPSTREAM for real authority |
| FR04-FR05 | lifecycle + execute use case | call-order spy, zero-read denial | CP01 | PLANNED with fake M08 |
| FR06 | snapshots domain, M04 head adapter | producer-consumer, race integration | CP02 | BLOCKED_UPSTREAM |
| FR07-FR08 | application ports + execute use case | architecture, branch matrix | CP01 local; CP02+ real | PLANNED/BLOCKED_UPSTREAM |
| FR09-FR10 | lifecycle, clock/cancellation and revalidation ports | deadline/cancel/midflight race | CP01 fake; CP02/06 real | PLANNED |
| FR11-FR12 | outcomes and response mapping | status/evidence consumer matrix | CP02/CP05 | BLOCKED_UPSTREAM |
| FR13 | policy POST port and response mapping | nested canary regression | CP01 fake; CP05/06 real | PLANNED |
| FR14 | `public/v1/errors.py`, mapping | schema/OpenAPI/HTTP matrix | CP00/CP01 | PLANNED |
| FR15 | cursor port/codec | property, tamper and cross-context | CP01/CP02 | PLANNED |
| FR16 | audit port/adapter | schema, redaction, sink failure | CP01/CP06 | PLANNED; real sink blocked |
| FR17 | capability use case/public contract | dependency-state projection | CP00/CP06 | PLANNED |
| FR18 | execute use case + REST adapter | shared adapter fixture, architecture | CP01/CP06 | REST PLANNED; internal/MCP NOT_APPLICABLE_UNTIL_ENABLED |
| FR19 | public V1 schemas/runtime models | compatibility and major rejection | CP00/CP06 | PLANNED |
| FR20 | deterministic mapping/lifecycle | replay/property comparison | CP01/CP06 | PLANNED |

## Acceptance scenario evidence map

| Scenarios | Focused test target | Observable proof | Gate |
| --- | --- | --- | --- |
| AC01-AC03 | CP01 fake boundary/security | 401/deny/policy error and zero L3 calls | CP01 |
| AC04-AC05 | structured+lineage integration | IDs, policy ref, separate pins and correct evidence association | CP02 |
| AC06-AC09 | snapshot/policy race suite | no mixed version, no CURRENT fallback, revoke blocks release | CP02/CP06 |
| AC10-AC11 | branch/status/evidence matrix | required != ANSWERED; optional PARTIAL; gap status | CP02/CP05 |
| AC12 | nested security canary | zero forbidden copies across every output surface | CP01/05/06 |
| AC13 | cursor property/security | tamper/cross-binding rejected before dependency calls | CP01/02 |
| AC14 | budget boundary/fuzz | stable code and zero unbounded plan/read | CP01/06 |
| AC15 | adapter parity/architecture | all enabled adapters call one use case | CP06 |
| AC16 | deterministic replay | normalized boundary diff is empty | CP01/06 |

## Contract ownership map

| Contract | Producer | M01 relationship | Gate |
| --- | --- | --- | --- |
| Knowledge query/response/error/capability/audit V1 | L4-M01 | owns | CP00/01 |
| Verified principal | security/platform identity | consumes through port | CP01 real authority |
| Policy decision/context | L4-M08 / Layer 5 owner | consumes through port | CP01 real authority |
| Head/receipt/lineage | L3-M04 | consumes public V1 | CP02 |
| Retrieval plan | L4-M02 | consumes public V1 | CP02+ |
| Retrieval results | L4-M03-M06 | consumes public V1 | CP02/03/04 |
| Composed evidence | L4-M07 | consumes public V1 | CP02/05 |
| Audit acknowledgement | audit owner | produces metadata through port | CP01 fake; CP06 real |

## Task-level requirement map

Every row maps implementation, verification, and evidence tasks. A pending evidence task keeps the
real checkpoint blocked even when its local implementation/test task has passed.

| Requirement | Implementation tasks | Test tasks | Evidence tasks |
| --- | --- | --- | --- |
| FR01 | T009, T047, T068 | T017, T077, T078 | T095, T096 |
| FR02 | T023, T028, T047 | T030, T078, T092 | T096, T098 pending |
| FR03 | T037, T056, T061 | T062, T079, T086 | T096 |
| FR04 | T047, T068 | T051, T077, T080 | T096, T097 pending |
| FR05 | T038, T047 | T051, T079, T086 | T096 |
| FR06 | T039, T057 | T063, T080, T081 | T096 local, T097 pending |
| FR07 | T036-T047 | T075, T076 | T096, T097 pending |
| FR08 | T040, T047 | T052, T082 | T096 local, T097 pending |
| FR09 | T043, T047 | T053, T092 | T096, T098 pending |
| FR10 | T038, T039, T047 | T053, T081 | T096 local, T097/T098 pending |
| FR11 | T027, T048, T073 | T034, T077, T082 | T096, T097 pending |
| FR12 | T011, T027, T048 | T018, T034, T080 | T096 local, T097 pending |
| FR13 | T012, T049, T073 | T054, T083, T085, T089 | T096 |
| FR14 | T013, T023, T071, T073 | T030, T078, T089, T092 | T096, T098 pending |
| FR15 | T044, T058 | T064, T084, T090 | T096, T097 pending |
| FR16 | T013, T042, T059 | T054, T065, T085 | T096, T098 pending |
| FR17 | T014, T050, T060, T069 | T055, T067, T077, T086 | T095, T096, T098 pending |
| FR18 | T068, T070, T072 | T077 | T096, T098 pending |
| FR19 | T003-T022, T073 | T017-T020, T077 | T095, T096 |
| FR20 | T024, T047 | T031, T091 | T096, T098 pending |

| Business rule | Implementation tasks | Test tasks | Evidence tasks |
| --- | --- | --- | --- |
| BR01 | T037, T038, T047 | T051, T079, T086 | T096 |
| BR02 | T026, T039, T057 | T033, T080, T081 | T096 local, T097 pending |
| BR03 | T039, T057 | T063, T080 | T097 pending |
| BR04 | T037, T038, T049 | T051, T083 | T096 |
| BR05 | T027, T041, T048 | T034, T082 | T096 local, T097 pending |
| BR06 | T040, T041, T076 | T082 | T097 pending |
| BR07 | T023, T024, T043, T047 | T030, T052, T092 | T096, T098 pending |
| BR08 | T012, T013, T049, T058 | T054, T083-T085, T089 | T096 |
| BR09 | T044, T058 | T064, T084, T090 | T096, T097 pending |
| BR10 | T036-T046, T075 | T076 | T096, T097 pending |

| Non-functional requirement | Implementation tasks | Test tasks | Evidence tasks |
| --- | --- | --- | --- |
| NFR01 security/privacy | T012, T013, T037, T049 | T079, T083, T085, T089 | T096, T097 pending |
| NFR02 consistency/determinism | T026-T028, T047, T053 | T080, T081, T091 | T096, T097 pending |
| NFR03 observability | T045, T059, T067 | T077, T085 | T096, T098 pending |
| NFR04 bounded performance | T023, T024, T043, T047 | T078, T092, T093 pending | T096, T098 pending |
| NFR05 operability/readiness | T045, T050, T060, T069 | T055, T067, T077 | T096, T098 pending |
| NFR06 compatibility/ownership | T003-T022, T036-T046, T068-T076 | T017-T020, T076, T077 | T095, T096 |

| Acceptance scenario | Implementation tasks | Test tasks | Evidence tasks |
| --- | --- | --- | --- |
| AC01 | T037, T056, T068 | T077, T079, T086, T089 | T096 |
| AC02 | T037, T056 | T079, T090 | T096 |
| AC03 | T038, T047 | T051, T079, T086, T089 | T096 |
| AC04 | T047, T048 | T051, T080, T086 | T096 synthetic, T097 pending |
| AC05 | T026, T039 | T080 | T096 synthetic, T097 pending |
| AC06 | T039, T047 | T081 | T096 synthetic, T097 pending |
| AC07 | T010, T039 | T017, T080 | T097 pending |
| AC08 | T039, T057 | T063, T080 | T097 pending |
| AC09 | T038, T047, T049 | T081, T083 | T096 synthetic, T098 pending |
| AC10 | T040, T047 | T052, T082 | T096 local, T097 pending |
| AC11 | T027, T041, T048 | T034, T082 | T096 local, T097 pending |
| AC12 | T049, T059 | T083, T085 | T096, T098 pending |
| AC13 | T044, T058 | T064, T084, T090 | T096, T097 pending |
| AC14 | T023, T028, T071 | T030, T078, T092 | T096, T098 pending |
| AC15 | T068, T070, T075 | T076, T077 | T096, T098 pending |
| AC16 | T024, T047 | T031, T091 | T096, T098 pending |
