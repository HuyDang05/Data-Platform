# Traceability: L4-M04 Semantic / Vector Retriever

| Requirements | Design decision | Acceptance | Planned evidence | Gate |
| --- | --- | --- | --- | --- |
| FR01, FR04, FR20 | exact context/binding; R-02/R-04 | AC09, AC10, AC15 | coherence, unknown-major, projection/receipt tests | CP00 local; CP03 real |
| FR02, FR03 | pre-rank proof; R-05 | AC07, AC08 | zero-call spy, denied-first real corpus | CP00 design; CP03 BLOCKED |
| FR05 | public lexical preparation; R-03 | AC01, AC03, AC13 | fixed terms/root/checksum consumer fixtures | CP03 BLOCKED on owner |
| FR06 | public dense preparation; R-03 | AC02, AC03, AC12, AC13 | 1024/norm/revision/policy fixtures | CP03 BLOCKED on owner |
| FR07, FR08 | one/two public calls; R-02/R-09 | AC01, AC02, AC04, AC11 | call spy + status matrix | local then CP03 real |
| FR09, FR10 | atomic admission; R-06 | AC10, AC14, AC15 | tenant/binding/rank/score/path corruption | CP03 |
| FR11, FR12 | INV08 and RRF; R-07 | AC04-AC06, AC15 | formula/tie/duplicate/conflict vectors | CP03 local; CP05 handoff |
| FR13 | finite depth/output | AC04, AC18 | boundary/property/call-count tests | CP03/06 |
| FR14 | planner-owned degradation; R-09 | AC11, AC12 | explicit/AUTO/necessity matrix | CP03/05 |
| FR15 | pointer-only evidence; R-08 | AC05, AC16, AC17 | schema absence + no-private-read architecture | CP05; hydration BLOCKED |
| FR16 | deadline/retry bounds; R-10 | AC18 | fake clock/cancel/transient classification | CP03 local; CP06 real |
| FR17, FR18, FR22 | minimized/inert data | AC07, AC10, AC19 | canary logs/errors/telemetry + injection | CP03/06 |
| FR19 | deterministic exact path; R-07/R-11 | AC15 | replay/property/golden order | CP03 local; CP06 real |
| FR21 | evidence separation; R-11/R-12 | AC14 | locked corpus/evidence manifest review | CP03/06 BLOCKED |

## Producer blockers before real execution is READY

1. L2-M07/profile owner publishes lexical query preparation with analyzer/vocabulary/checksum rules.
2. L2-M07/profile/security owners publish a local approved dense query encoder contract.
3. L3-M04 supplies verified L3-M02 projection version for CURRENT binding.
4. M08 and L3-M02 accept lossless PRE_RANK mapping for every mandatory obligation.
5. Evidence owner assigns authorized text/citation hydration; until then result stays pointer-only.
6. Integration owners supply real pgvector/HNSW, locked 391/26 corpus and immutable evidence SHA.

These blockers do not prevent CP00 design review or local domain/RRF/consumer fixtures. They prevent
real LEXICAL/DENSE/HYBRID readiness and any L4-CP03 PASS claim.

## Implemented local evidence (2026-11-22)

| Requirement group | Code | Local tests | Evidence / readiness |
| --- | --- | --- | --- |
| FR01-FR04, FR20 | `public/v1/`, `domain/bindings.py`, `adapters/m02_plan.py`, `adapters/m08_context.py` | contract parity, context/policy gates, authorization/isolation | CP00 DRAFT verified; producer acceptance BLOCKED |
| FR05-FR08 | `application/ports.py`, `adapters/query_preparation.py`, `adapters/l3_vector.py` | preparation, L3 mapping, one/two-call application tests | fake public ports PASS; T045-T046 BLOCKED |
| FR09-FR13, FR19 | `domain/candidates.py`, `domain/fusion.py`, `application/retrieve_semantic.py` | integrity, RRF, replay, local quality and latency | local candidate PASS; real corpus/HNSW T047 BLOCKED |
| FR14-FR16 | `domain/execution.py`, `composition.py` | explicit modes, budgets, retry/deadline/cancellation, handoff | local PASS; real races and composition T048-T049 BLOCKED |
| FR17-FR18, FR22 | safe errors, pointer-only public result, safe telemetry | redaction, injection and architecture negatives | local PASS; real CP06 BLOCKED |
| FR21 | README, registry and checkpoint/evidence documents | no skip/xfail real-lane placeholders | evidence truth maintained; CP03/05/06 remain BLOCKED |

Local evidence is `integration/layer4/evidence/CP03/l4-m04-local-candidate.md`. Quality-gate evidence
is `integration/layer4/evidence/CP06/l4-m04-quality-gates.md`. The real evidence files remain absent
until T045-T049 genuinely pass on one immutable SHA.
