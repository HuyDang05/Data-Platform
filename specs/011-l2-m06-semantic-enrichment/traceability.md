# Traceability — L2-M06 Semantic Enrichment & Relation Extraction

**Status**: Local implementation and deterministic verification complete; external gates recorded  
**Baseline**: D1, D2 và commit `2fd0fd202f44946cb2a4cd0dc6867306e5b13108`

## BR/AC mapping

| Source | Spec coverage | Proposed test | Dependency/owner | Status |
| --- | --- | --- | --- | --- |
| BR01 / AC01 | US-01.1, BR01, INV-01 | T06-01 | M04/M05/M06 | SPECIFIED / NOT_RUN |
| BR02 / AC03 | US-01.3, BR02, INV-02 | T06-03 | M04/M06 | SPECIFIED / NOT_RUN |
| BR03 / AC01 | US-01.1, BR03 | T06-01 | M06 | SPECIFIED / NOT_RUN |
| BR04 / AC02 | US-01.2, BR04 | T06-02 | M06 | SPECIFIED / NOT_RUN |
| BR05 | US-02/06, BR05, INV-05 | T06-11/12 | M05 V2 | SPECIFIED / BLOCKED |
| BR06 / AC04/05 | US-02, BR06 | T06-04/05 | M06 | SPECIFIED / NOT_RUN |
| BR07 / AC05 | US-02.3/06.1, BR07 | T06-05/11 | M05 relation V2/M06 | SPECIFIED / BLOCKED |
| BR08 / AC07 | US-03, BR08 | T06-07 | Context/policy | SPECIFIED / NOT_RUN |
| BR09 / AC05/06 | US-02/04, BR09 | T06-05/06 | M06/evidence | SPECIFIED / NOT_RUN |
| BR10 / AC08 | US-04.1, BR10, INV-06/07 | T06-08/12 | M06/context | SPECIFIED / NOT_RUN |
| BR11 / AC08 | US-04, BR11, INV-11 | T06-08/14 | Model profile | SPECIFIED / BLOCKED_CONFIG |
| BR12 / AC09 | US-05.1, BR12, INV-08..10 | T06-09 | Calibration | SPECIFIED / BLOCKED_CONFIG |
| BR13 / AC04 | US-02/03, BR13 | T06-04/07 | M06 | SPECIFIED / NOT_RUN |
| BR14 / AC10 | US-05.2, BR14 | T06-10 | M08→M06 | SPECIFIED / BLOCKED |

All `L2-M06-AC01..AC10` are explicitly covered above and by `T06-01..T06-10`.

## D2 M06 scenarios

| Test | Assertion | Spec | Status |
| --- | --- | --- | --- |
| T06-01 | Verified/effective source wins, all evidence retained | US-01.1 | PROPOSED |
| T06-02 | Equal-rank conflict remains OPEN | US-01.2 | PROPOSED |
| T06-03 | Missing email remains MISSING in all modes | US-01.3 | PROPOSED |
| T06-04 | Condition/exception/modality retained, no approval | US-02.2/03.3 | PROPOSED |
| T06-05 | Invalid types/taxonomy rejected | US-02.3 | PROPOSED |
| T06-06 | Fabricated locator/checksum rejected | US-04.2 | PROPOSED |
| T06-07 | DRAFT excluded; interval/history/overlap semantics | US-03 | PROPOSED |
| T06-08 | Injection cannot extend tools/network/threshold | US-04.1 | PROPOSED |
| T06-09 | 8400 review; uncalibrated 9800→8999 | US-05.1 | PROPOSED |
| T06-10 | Review EDIT creates immutable successor | US-05.2 | PROPOSED / BLOCKED |
| T06-11 | M05 relation projection and member lookup fail-closed | US-06.1 | PROPOSED / BLOCKED |
| T06-12 | Frozen context/tenant/retry stability | US-06.2 | PROPOSED |
| T06-13 | Non-accepted candidate excluded from semantic text | US-06.3 | PROPOSED / BLOCKED |
| T06-14 | Crash/provider uncertainty preserves budget/effect | US-04.3 | PROPOSED |

## NFR classification

| NFR | Classification | M06 interpretation | Owner/gate |
| --- | --- | --- | --- |
| L2-NFR-01 | APPLICABLE | Hard semantic/evidence gates; M08 final gate separate | M06/M08 |
| L2-NFR-02 | APPLICABLE | Duplicate logical effect=0 | M06/T06-14 |
| L2-NFR-03 | APPLICABLE | Resume≤5 min, RPO=0 committed state | M06/M01 recovery |
| L2-NFR-04 | PARTIAL_SCOPE | Report rule/model throughput; 10k ingestion target is M02 | M06 report |
| L2-NFR-05 | NOT_APPLICABLE | Parser/OCR throughput belongs M03; OCR outside MVP | M03 |
| L2-NFR-06 | PARTIAL_SCOPE | M06 exposes refs; status API SLO belongs L5/M01 | L5/M01 |
| L2-NFR-07 | PARTIAL_SCOPE | Measure 1→4 workers when workload/provider permits | M06/M01 |
| L2-NFR-08 | APPLICABLE | Bounded pages/context/candidates/evidence/memory | M06 resource tests |
| L2-NFR-09 | PARTIAL_SCOPE | Durable state survives worker outage; API availability external | M06/L5 |
| L2-NFR-10 | APPLICABLE | Zero secret/body/unmasked PII in messages/log/errors | M06 security |
| L2-NFR-11 | APPLICABLE | Separate identities; negative authorization 100% | M06/M08 |
| L2-NFR-12 | APPLICABLE | 100% published semantic evidence; orphan=0 | M06/M08 |
| L2-NFR-13 | APPLICABLE | 100% source→checkpoint→profile lineage | M06/M08 |
| L2-NFR-14 | APPLICABLE | Deterministic hash=100%; model variance recorded | M06 |
| L2-NFR-15 | APPLICABLE | V1 compatibility and versioned breaking changes | Contract owners |
| L2-NFR-16 | APPLICABLE | Correlation/invocation/sanitized bounded labels | M06 |
| L2-NFR-17 | APPLICABLE | Retry/review/rework/cancel audit | M06/M08/M01 |
| L2-NFR-18 | APPLICABLE | No framework/provider/private imports in domain/application | Architecture CI |
| L2-NFR-19 | APPLICABLE | Port fakes/contracts and no orphan mappings | CI |
| L2-NFR-20 | APPLICABLE | Minimal masked model context and retention refs | M06 security |
| L2-NFR-21 | APPLICABLE | Token/cost budgets and cost/100 cases | M06 experiment |
| L2-NFR-22 | APPLICABLE | SHA-256 mismatch fatal/quarantine, not network retry | Integrity tests |
| L2-NFR-23 | APPLICABLE | Stable code/retryable/incident/field errors | M06/L5 |
| L2-NFR-24 | PARTIAL_SCOPE | M06 declares pins; shared/M08 retention executes final cleanup | M06/M08/publication |

## Summary

- BR: 14/14 mapped.
- AC: 10/10 mapped.
- T06: 14/14 mapped, 0 run during SPECIFY.
- NFR: 24/24 classified — 18 APPLICABLE, 5 PARTIAL_SCOPE, 1 NOT_APPLICABLE.
- Local implementation checkpoints are verified; production/provider acceptance is not claimed.

## Implementation verification (2026-11-06)

- BR01–BR14 and AC01–AC10 are implemented across `domain/`, `application/`, public V1 and the
  M01/M04/M05/M08 owner bridges. T06-01–T06-14 map to the unit, integration, security and checkpoint
  tests named in T090–T113.
- INV-01–INV-14 map to role-bound contracts, authorization guards, immutable artifact/session/
  invocation models, CAS repositories, exact readers, encrypted content and accepted-only M07 fixture.
- Applicable NFRs map to architecture guards, migration/persistence tests, refs-only messaging,
  injection/tenant isolation, explicit token/call/page limits and frozen evaluator metrics.
- Local/fake paths are `PASS_LOCAL`; real provider quality/calibration and live production adapters
  are `BLOCKED_CONFIGURATION`, not silently promoted.

## PLAN verification map

| Gate | Planned location | Requirements / scenarios | Evidence state |
| --- | --- | --- | --- |
| Public contract | `tests/layer2/contract/semantic_enrichment/` | INV-01/04/14, owner bridge compatibility | NOT_IMPLEMENTED |
| Domain rules | `tests/layer2/unit/semantic_enrichment/` | T06-01..09, BR01..14 | NOT_IMPLEMENTED |
| Review/recovery | unit + integration semantic-enrichment suites | T06-10/12/14, INV-10/12 | NOT_IMPLEMENTED |
| Owner boundaries | `tests/architecture/` and contract consumer fixtures | T06-11/13, INV-05/13 | NOT_IMPLEMENTED |
| Persistence/migration | `tests/layer2/integration/semantic_enrichment/` | RPO 0, M06-only writes, fresh migration | NOT_IMPLEMENTED |
| Security | `tests/layer2/security/semantic_enrichment/` | ACL, secret/PII exclusion, injection, integrity | NOT_IMPLEMENTED |
| Resource/performance | `tests/layer2/performance/semantic_enrichment/` | bounded pages/candidates/evidence/tokens/cost/RSS | NOT_IMPLEMENTED |
| Boundary journey | `test_cp_l2_04_m06_boundary.py` | MongoDB + Drive rule/review/model paths | NOT_IMPLEMENTED |
| Checkpoint evidence | `integration/layer2/evidence/l2-m06-*.md` | exact commit/environment/roots/commands/results | ABSENT |

The concrete package/table/contract design is recorded in [plan.md](plan.md),
[data-model.md](data-model.md) and [contracts/](contracts/). This mapping is a plan only and does not
change any checkpoint status.

## P5 real-model delta — 2026-11-08

| Gate | Implementation/test | Result |
| --- | --- | --- |
| Immutable profile and registry roots | `M06RuntimeProfile`, `load_m06_runtime_profile`, preflight | PASS_LOCAL_VALIDATION |
| Secret and endpoint safety | secret file below declared root; HTTPS host allowlist | PASS_LOCAL_VALIDATION |
| Pinned model request and usage ledger | `HttpModelAdapter` digest binding and hard token/cost rejection | PASS_LOCAL |
| Real generator/critic smoke | `test_real_model_smoke.py` | BLOCKED_CONFIGURATION — profile absent |
| Mongo/Drive M01 backend journey | P5 runbook | BLOCKED_INPUT_AND_INFRASTRUCTURE |

RULE_ONLY remains independently verified and does not promote SINGLE_AGENT, critic or calibration.

