# Traceability: L4-M01 Unified Data & Knowledge Access API

Status legend: `PLANNED`, `BLOCKED_UPSTREAM`, `NOT_APPLICABLE_UNTIL_ENABLED`. This file is a design
map, not test evidence.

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
