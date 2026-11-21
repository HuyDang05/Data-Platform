# Traceability: L4-M02 Retrieval Planner & Router

The original design matrix below is retained for planning history. The implementation update at the
end is authoritative as of 2026-11-21. A real gate is never implied by a local test.

| Requirement | Design element | Planned test/evidence | Checkpoint |
| --- | --- | --- | --- |
| FR01 Input validation | `PlanningRequestV1`, context validators | Invalid/duplicate/cross-org/schema property matrix | CP00/02 |
| FR02 Intent classification | closed rule set and tagged query | Rule table/golden decision unit tests | CP02 |
| FR03 Exact-ID priority | `ExactAnchorV1`, exact rule priority | AC01 one-step structured fixture | CP02 |
| FR04 Ambiguity | terminal non-plan decision | AC03/AC16 ambiguous and seven-state property tests | CP02 |
| FR05 Structured routing | STRUCTURED step mapping | Curated consumer contract and exact-filter tests | CP02 |
| FR06 Lexical routing | text profile descriptor, LEXICAL step | Vocabulary/profile/filter coverage tests | CP03 |
| FR07 Dense routing | encoder/model/profile descriptor | Exact-root mismatch/substitution negatives | CP03 |
| FR08 Hybrid routing | explicit two-branch rule; AUTO-only degrade | HYBRID no-degrade and AUTO warning examples | CP03 |
| FR09 Graph routing | typed graph rule/selector gate | Allowlist, direction, depth/node/token tests; AC02 negative | CP04 |
| FR10 Lineage routing | exact lineage anchor/limits | M04 consumer and filename-not-proof tests | CP02 |
| FR11 AUTO minimality | rule cost tuple and modality order | Minimality/golden plan property tests | CP02/03/04 |
| FR12 REQUIRED/OPTIONAL | necessity and `on_failure` invariants | Failure/warning matrix across modalities | CP02-05 |
| FR13 Filter intersection | named filter dimensions/coverage | Denied-source canary, subset/property, unsupported pushdown | CP01 fake; modality real gates |
| FR14 Snapshot preservation | immutable binding/ref equality | Multi-scope, mixed-version, rejected PINNED tests | CP02 |
| FR15 Budget enforcement | `PlanningBudgetV1`, allocator | Boundary/fuzz/impossible-deadline and p95 fixture | CP02 local; CP06 measured |
| FR16 Dependency DAG | topological validator | cycle/orphan/cardinality/output-kind property tests | CP02/04 |
| FR17 Safe decisions | `PlanningDecisionV1` codes/categories | Schema parity and M01 consumer mapping | CP00/01 |
| FR18 Injection resistance | closed enums/no expression fields | SQL/Cypher/prompt negative corpus | CP01/02 |
| FR19 Determinism | canonical serialization/IDs/fingerprint | randomized-order byte-equivalent replay | CP02 local; CP06 real |
| FR20 Boundary compliance | package structure/public adapters | architecture import and no-driver/no-ORM tests | CP00/06 |
| FR21 Data minimization | safe fingerprint/diagnostics | raw query/token/denied-ID canary scan | CP01/02 |
| FR22 Compatibility | strict V1 schema/rule version | unknown field/major and additive consumer tests | CP00/06 |

## Acceptance scenario mapping

| Acceptance | Primary evidence | Honest initial status |
| --- | --- | --- |
| AC01 exact order | `planned-exact-order-v1.json`, unit + curated consumer | Design example only; CP02 integration BLOCKED |
| AC02 order mentioned in PDF | `unsupported-order-mention-v1.json`, graph allowlist negative | Expected unsupported at HEAD |
| AC03 ambiguous customer | terminal non-plan golden/property test | Not implemented |
| AC04 Customer-Order-Ticket path | typed DAG fixture + real graph path | Local design; real CP04 BLOCKED |
| AC05 exact-reference lineage | lineage consumer fixture + real M04 read | Local design; real CP02 BLOCKED |
| AC06 AUTO/explicit text | `auto-lexical-only-v1.json`, mode matrix | Design example; CP03 BLOCKED |
| AC07 profile mismatch | root/model/vocabulary negative matrix | CP03 BLOCKED |
| AC08 denied source | serialized canary scan | M08 contract dependency unresolved |
| AC09 filter intersection | set/predicate property tests | Not implemented |
| AC10 two scopes | binding/replay fixture | Not implemented |
| AC11 rejected PINNED | no-fallback contract negative | Not implemented |
| AC12 REQUIRED/OPTIONAL loss | capability failure matrix | Not implemented; real gates modality-specific |
| AC13 budget/deadline | boundary/fuzz/allocator tests | DRAFT constants pending CP00 review |
| AC14 deterministic replay | randomized input order normalized diff | Not implemented |
| AC15 injection | security negative corpus | Not implemented |
| AC16 missing/unknown/redacted | seven-state/ambiguity matrix | Not implemented |

## Checkpoint evidence ownership

| Checkpoint | M02-owned evidence | External evidence required for PASS |
| --- | --- | --- |
| L4-CP00 | schemas/examples, rule/budget decisions, architecture/compatibility review | M01/M08/L3 producer owners accept context/capability mappings |
| L4-CP02 | exact/ambiguity/filters/bindings/DAG/lineage local suites | real policy, L3-M01 and L3-M04 head/receipt/lineage consumer run |
| L4-CP03 | text routing/profile/no-degrade suites | public query-preparation metadata, real L3-M02 filter/profile gate |
| L4-CP04 | typed graph/DAG/token/unsupported-path suites | accepted token mapping, real L3-M03 target and typed path evidence |
| L4-CP05 | required/optional plan semantics consumed by orchestrator | retriever/composer response behavior on integrated fixtures |
| L4-CP06 | deterministic replay, architecture/security/full gates, planner p95 | one-SHA real all-port E2E, policy and platform performance evidence |

## Blocker-to-unlock matrix

| Blocker | Producer owner | Consumer impact | Unlock evidence |
| --- | --- | --- | --- |
| M08 context not accepted | L4-M08/Layer 5 policy | no business executable plan | versioned context + negative spoof/deny consumer tests |
| L3 checkpoints DRAFT/BLOCKED | L3-M01-M04 | local candidates only | real target, immutable SHA and checkpoint commands/results |
| query profile source absent | L3-M02/L2-M07 | no text executable plan | versioned analyzer/encoder/profile descriptor + parity tests |
| CURRENT graph token mismatch | L3-M03/M04 | CURRENT GRAPH unavailable | lossless public mapping + producer/consumer test |
| no DocumentMention→Order | L2-M06/L3-M03/product | AC02 unsupported | accepted relation contract, evidence fixture, real path test |
| heterogeneous pushdown | M08 + L3-M01-M04 | affected step blocked | capability descriptor and pre-limit/top-k/path security tests |

## Implementation update — 2026-11-21

M02 local verification is PASS; real producer/consumer checkpoints remain BLOCKED. Evidence lives
under `integration/layer4/evidence/CP00`, `CP02`, `CP03`, `CP04`, and `CP06`.

| Requirement | Implemented code and exact coverage | Status |
| --- | --- | --- |
| FR01 | V1 DTOs, adapters, use-case validation; schema/values/adapter tests | Local PASS; CP00/02 |
| FR02 | closed `domain/rules.py`; rule and route tests | Local PASS |
| FR03 | exact-anchor structured priority; exact acceptance | Local PASS |
| FR04 | typed ambiguity zero-plan; decision/ambiguity tests | Local PASS |
| FR05 | STRUCTURED mapping; exact/route tests | Local PASS; real M01 BLOCKED |
| FR06 | profile-bound LEXICAL; text/profile tests | Local PASS; CP03 BLOCKED |
| FR07 | dense model/profile gate; capability/text tests | Local PASS; CP03 BLOCKED |
| FR08 | HYBRID no-degrade; rule/text tests | Local PASS; CP03 BLOCKED |
| FR09 | structured-to-graph DAG; graph/token tests | Local PASS; CP04 BLOCKED |
| FR10 | exact LINEAGE; lineage tests | Local PASS; real M04 BLOCKED |
| FR11 | deterministic AUTO; rules/degradation tests | Local PASS |
| FR12 | necessity/failure invariants; plan/degradation tests | Local PASS; real lanes BLOCKED |
| FR13 | narrowing intersection; filter/security tests | Local PASS; pushdown BLOCKED |
| FR14 | immutable binding adapter; snapshot tests | Local PASS; real M04 BLOCKED |
| FR15 | finite caps/allocator; budget/performance tests | Local PASS; CP06 BLOCKED |
| FR16 | topological aggregate; plan/graph tests | Local PASS |
| FR17 | stable safe decisions; example/decision tests | Local PASS |
| FR18 | closed rules/no expressions; injection corpus | Local PASS |
| FR19 | canonical IDs/fingerprint; randomized replay | Local PASS |
| FR20 | public facade/ports/adapters; architecture tests | Local PASS |
| FR21 | safe diagnostics/canonical inputs; canary scans | Local PASS |
| FR22 | strict immutable V1; parity/drift/consumer tests | Local PASS; DRAFT |

| Acceptance | Exact implementation test | Status |
| --- | --- | --- |
| AC01 | `test_acceptance_exact_and_ambiguity.py` | Local PASS; CP02 BLOCKED |
| AC02 | `test_acceptance_graph.py` | Typed unsupported PASS |
| AC03 | `test_acceptance_exact_and_ambiguity.py` | Local PASS |
| AC04 | `test_acceptance_graph.py` | Local PASS; CP04 BLOCKED |
| AC05 | `test_acceptance_lineage.py` | Local PASS; CP02 BLOCKED |
| AC06 | `test_acceptance_text_modes.py` | Local PASS; CP03 BLOCKED |
| AC07 | `test_capabilities.py`, text acceptance | Local PASS; CP03 BLOCKED |
| AC08 | `security/test_authorized_filters.py` | Local PASS; M08 BLOCKED |
| AC09 | `test_filters.py`, authorization adapter | Local PASS |
| AC10 | snapshot adapter/acceptance | Local PASS |
| AC11 | snapshot adapter/acceptance | Local PASS |
| AC12 | `test_acceptance_degradation.py` | Local PASS; real lanes BLOCKED |
| AC13 | budget acceptance/performance | Local PASS |
| AC14 | `test_determinism.py` | Local PASS |
| AC15 | `security/test_injection_resistance.py` | Local PASS |
| AC16 | values and ambiguity tests | Local PASS |
