# Traceability: L4-M07 Context & Evidence Composer

| Requirement group | Planned surface | Verification | Evidence/status |
| --- | --- | --- | --- |
| FR01-FR05 authority/snapshot/membership | request V1, authority/binding, M02/M08/M03 adapters | contract, tenant/scope/current-pinned/revoke | CP00 pre-gate; CP02/06 BLOCKED |
| FR06-FR07 fields/identity | typed evidence and canonical dedupe | absent-field and identity mutation/property | CP02/05 BLOCKED |
| FR08 score/fusion | semantic adapter and fusion proof | M04 consumer, no-refusion, forbidden import | CP03/05 BLOCKED |
| FR09 seven field states | structured evidence | seven-state round trip/property | CP02/05 BLOCKED |
| FR10 graph evidence | graph relation/path | direction, checksum and missing edge | CP04/05 BLOCKED |
| FR11-FR13 support/citation | assertion, support link, claim profile | bijection, citation mutation, lineage matrix | CP02/05 BLOCKED |
| FR14-FR16 conflict/wording | conflict groups and finite templates | validity overlap, score rejection, wording strength | CP05 BLOCKED |
| FR17-FR18 status/failure | decision precedence | exhaustive table, optional/required outage, no-match | CP02/05/06 BLOCKED |
| FR19-FR20 POST/revalidation | redaction addresses and handoff | canary, POST mask/drop, policy/head race | CP05/06 BLOCKED |
| FR21 determinism | ordering/fingerprint | golden vectors and 100 replays | CP03/05/06 BLOCKED |
| FR22-FR24 bounds/safety/injection | budget, diagnostics, template input | deadline/no-I/O, log scan, prompt injection | CP05/06 BLOCKED |
| FR25-FR26 compatibility/evidence | V1 schemas, ledger, disabled composition | schema, architecture, registry, evidence labels | CP00/06 BLOCKED |

| Acceptance | Design/test owner | Checkpoint |
| --- | --- | --- |
| AC01, AC06-AC08 | support mapper + M06 adapter | CP02/05 |
| AC02, AC18-AC19 | M04 adapter + canonicalization/fingerprint | CP03/05/06 |
| AC03, AC09 | claim profiles + finite templates | CP05 |
| AC04, AC14 | M05 adapter + graph evidence | CP04/05 |
| AC05 | conflict grouping | CP05 |
| AC10-AC13 | structured evidence + bindings | CP02/05/06 |
| AC15-AC16 | composition decision | CP02/05 |
| AC17 | redaction addresses + M08 POST | CP05/06 |
| AC20-AC21 | authority/integrity guards + safe template input | CP05/06 |

SC-01..SC-08 require their automated and real-store evidence. Phase 1 artifacts cannot change any
checkpoint status.

## Implementation verification — 2026-11-22

| Surface | Implemented paths | Automated result | Evidence / status |
| --- | --- | --- | --- |
| V1 contracts | `public/v1/`, contract schemas/examples | Schema parity and producer-consumer tests pass | CP00 DRAFT verified; acceptance BLOCKED |
| Domain/application | `domain/`, `application/compose_evidence.py` | Unit/status/determinism/support tests pass | Module coverage 89.32% |
| M02-M06/M08 boundaries | `adapters/` | Contract, adapter, security, and architecture tests pass | D-02–D-08 remain explicit gates |
| Disabled composition | `composition.py`, Layer 4 root | Exact answer, insufficiency, safe-disabled, and replay tests pass | No API/worker/store/migration |
| Local integration | `tests/layer4/integration/context_evidence_composer/` | Focused 33 passed; Layer 4 377 passed | CP02–CP05 local candidate only |
| Repository gate | full `pytest`, Ruff, mypy | 1958 passed/14 skipped; Ruff pass; coverage 80.19%; 9 non-M07 mypy errors | CP06 BLOCKED |

FR01–FR26 and AC01–AC21 map to the implementation/test groups in `tasks.md`. SC-01–SC-08 are
implemented as local automated checks where possible, but their real-store/accepted-consumer claims
remain BLOCKED until the CP02–CP06 evidence lanes close.
