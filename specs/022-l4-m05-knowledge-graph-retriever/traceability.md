# Traceability: L4-M05 Knowledge Graph Retriever

| Requirements | Decision | Acceptance | Planned evidence | Gate |
| --- | --- | --- | --- | --- |
| FR01-FR03 | tagged directive/coherence; R-02 | AC01, AC04, AC05, AC11, AC18 | schema parity, zero-call invalid/injection | CP00 local; CP04 real |
| FR04-FR05 | exact binding; R-03/R-04 | AC07, AC08 | head/receipt/projection/history tests | CP00/CP04 BLOCKED |
| FR06 | pre-traversal proofs; R-05 | AC09, AC10 | zero-call spy, denied-first real fixture | CP00; CP04 BLOCKED |
| FR07, FR13-FR14 | status/necessity; R-06 | AC14 | outcome/exception/retry matrix | local then CP04 |
| FR08-FR10, FR12 | atomic topology/direction; R-07/R-08 | AC01-AC03, AC06, AC12-AC13 | endpoint/adjacency/cycle/duplicate/checksum | CP04 |
| FR11 | evidence honesty; R-09 | AC03, AC16 | schema absence and M06 handoff | CP05 BLOCKED |
| FR15 | cursor gate; R-10 | AC15 | tamper/cross-policy/snapshot/PATH tests | CP04 BLOCKED |
| FR16-FR17 | POST/revoke/safe telemetry | AC09, AC17, AC18 | revoke race and canary tests | CP04/CP06 |
| FR18 | evidence separation; R-12 | all | real Neo4j/M04 lane, latency, immutable manifest | CP04/06 BLOCKED |

## Producer blockers before real execution is READY

1. M02 publishes tagged directive and preserves full binding.
2. L3-M04 supplies graph projection and manifest-checksum attestation.
3. M08/L3-M03 accept total PRE_TRAVERSAL mapping.
4. L3-M03/M04 expose relation evidence and response identity proof.
5. M01/M08 propagate PINNED history reason/permission/audit reference.
6. L3-M03 publishes signed full-context cursor or M05 keeps it disabled.
7. L3-M03 normalizes denial at public boundary.
8. Integration supplies real Neo4j isolation/recovery/latency on one SHA.

These allow CP00/local fixtures but block real readiness and L4-CP04 PASS.

## Implementation status at 2026-11-22

Local implementation now covers the strict V1 contracts, framework-free domain, application ports,
M02/M08/L3 public adapters, disabled composition, architecture/security tests, local acceptance and
bounded validation benchmark. The targeted suite has 50 passing tests and M05-only branch-aware
coverage is 86.05%. Evidence is recorded in `integration/layer4/evidence/CP00/` and `CP04/`.

FR01-FR18 have local code/test coverage where public inputs permit it. AC items requiring real
producer acceptance, Neo4j, L3-M04 authority, races/recovery, locked latency or full M01-M08
composition remain BLOCKED under T045-T049 and must not be inferred from fake-port evidence.
