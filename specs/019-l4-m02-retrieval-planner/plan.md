# Implementation Plan: L4-M02 — Retrieval Planner & Router

**Branch**: `019-l4-m02-retrieval-planner` | **Date**: 2026-11-21 |
**Spec**: [spec.md](spec.md) | **Primary checkpoints**: L4-CP00, L4-CP02, L4-CP03, L4-CP04, L4-CP06

## Summary

Create one framework-free `layer4.retrieval_planner` module that accepts validated, server-owned
planning context and returns an immutable DRAFT V1 `PlanningDecisionV1`. A successful decision
contains a finite `RetrievalPlanV1` DAG; every other outcome is a stable, safe non-plan.

The planner uses versioned deterministic rules, exact anchors, authorization intersections,
per-scope pins and capability/profile descriptors. It never executes retrieval, prepares lexical/
dense queries, opens a store, generates SQL/Cypher, resolves fuzzy identity or mutates data. M01
owns orchestration/public errors, M08 owns policy, M03-M06 translate steps to Layer 3 requests, and
M07 owns fusion/composition.

Delivery is capability-gated. STRUCTURED + LINEAGE is the CP02 candidate. Text modes wait for
accepted profile metadata at CP03. CURRENT graph waits for L3-M03/M04 token compatibility at CP04.
Missing `DocumentMention -> Order` returns `UNSUPPORTED_RELATION_PATH`; no Layer 3 change is in scope.

## Constitution check

- [x] **One owner**: rules, contracts, DAG validation and fingerprints belong only to L4-M02;
  ingress, policy, retrieval and composition stay with their owners.
- [x] **Contract first**: strict DRAFT V1 schemas/examples precede domain/application work; unknown
  majors fail and semantic changes require compatibility tests/new version.
- [x] **Framework-free domain**: planner values, rules, intersections, DAG and fingerprints use
  standard-library domain types; Pydantic DTOs stay in `public/v1`.
- [x] **Public boundaries**: inputs arrive through public DTOs or M02-owned normalized values; no
  ORM, repository, driver or internal cross-module import.
- [x] **Data ownership**: no durable schema/migration. Plans are ephemeral; cache is excluded until
  isolation/revocation is separately proven.
- [x] **Safe operation**: tenant/policy/snapshot fail closed; limits/deadlines are finite; diagnostics
  omit raw queries/secrets/denied IDs; M02 performs no retry/store call.
- [x] **Evidence before claims**: local fixture/consumer lanes remain separate from real integration;
  this plan promotes no checkpoint.

### Post-design re-evaluation

PASS with no constitutional exception. Missing producer capabilities become typed non-plans or
documented blockers, never private access. No database/migration is introduced. Contracts and
validation artifacts separate local candidate evidence from real checkpoint evidence.

## Technical context

**Language/runtime**: Python 3.12.11; Pydantic 2.13.5 for strict DTOs; pytest 9.1.1,
jsonschema 4.25.1, ruff 0.16.6 and mypy 2.3.1. No new runtime dependency.

**Storage/migration namespace**: N/A. M02 is stateless and owns no database, tables, event log or
migration head. Initial cache is disabled.

**External systems/public dependencies**:

- L4-M01 `KnowledgeQueryV1` and remaining deadline.
- L4-M08 `AuthorizedQueryContextV1` and policy ID/version/checksum.
- L3-M04 head/receipt/lineage public V1 shapes.
- L3-M01 curated V1 query/visibility/filter limits.
- L3-M02 vector V1 profile, lexical/dense shapes and filter capabilities.
- L3-M03 graph V1 entity/relation allowlists, selector, depth/limit/timeout.
- M03-M06/M07 as consumers of normalized steps; M02 has no direct store protocol.

**Planner and plan budgets (DRAFT V1 candidate)**:

- maximum 4 scopes, 16 steps, 4 dependencies per step and 4 runnable independent branches;
- `top_k <= 20`, `page_size <= 100`, graph `max_hops <= 3`, `max_nodes <= 100`;
- lineage `limit <= 100`, `max_edges <= 12`, predecessor fan-out <= 20;
- max 100 asset IDs, 100 document IDs, 32 document types and 4 classifications;
- planner compute target p95 <=20 ms on a locked 16-step fixture, separately reported from M01;
- step timeouts must fit M01's remaining deadline; impossible deterministic allocation returns
  `L4-M02-BUDGET-UNSATISFIABLE`.

These values resolve the local design and remain DRAFT until CP00 review. Widening a maximum or
changing clamp/failure semantics requires compatibility evidence.

**Compatibility strategy**:

- Use `data-platform.l4.m02.*.v1`, schema `1.0`; reject unknown fields/majors.
- Optional diagnostics may be additive with consumer tests; changes to modes, reasons, steps,
  necessity, bindings, filters, budgets or dependencies require V2.
- Pin `rule_set_id`, version and checksum. Determinism hash uses canonical safe semantics, not raw text.
- Exact PINNED graph may be represented. CURRENT graph is unavailable until token compatibility.
- Explicit HYBRID never degrades in V1. AUTO lexical-only is allowed only for general text intent
  and emits `L4-M02-AUTO-DENSE-OMITTED`.

## Key technical decisions

1. Pure pipeline: validate → intersect filters → classify → evaluate capability/profile → select
   minimal rule → allocate budgets → build/validate DAG → canonicalize.
2. Tagged query semantics and closed typed anchors; raw names never enter `ExactAnchorV1`.
3. Normalize obligations into `AuthorizedFilterSetV1`; capability declares supported dimensions;
   any mandatory unsupported dimension blocks the step.
4. Full immutable binding per scope; equality covers manifest/checksum/receipt/projection versions.
5. Capability descriptor includes state, contract/version/checksum, filter support and profile roots.
6. Closed rule data, not executable expressions. AUTO minimizes required branches, step count and
   fixed modality order.
7. Explicit HYBRID requires both branches; AUTO lexical-only is the single V1 text degradation.
8. Stable step IDs/fingerprint derive from canonical safe inputs, scope/modality/ordinal and rule set.
9. Graph uses only public types/directions. CURRENT is gated and missing order-mention path is a non-plan.
10. REQUIRED/OPTIONAL is selected by rule, never changed after capability failure.
11. Deadline allocation is deterministic and never extends M01's remaining time.
12. Final validation checks IDs, bindings, filters, limits, acyclic/topological DAG, compatible
    dependency output kinds and safe diagnostics.

## Concrete structure

```text
src/data_platform/layer4/retrieval_planner/
├── __init__.py
├── README.md
├── domain/{errors.py,values.py,filters.py,capabilities.py,budgets.py}
├── domain/{rules.py,steps.py,plans.py,canonicalization.py}
├── application/{plan_retrieval.py,ports.py}
├── public/v1/{common.py,planning.py,__init__.py}
└── adapters/{authorized_context.py,snapshot_context.py,capability_profile.py}

tests/layer4/{unit,contract,security,architecture,integration,performance}/retrieval_planner/
specs/019-l4-m02-retrieval-planner/
integration/layer4/evidence/{CP00,CP02,CP03,CP04,CP06}/
```

Adapters translate accepted public DTOs into M02 values; they do not call stores. Layer 4
composition may inject them after M01/M08 contracts exist. M02 adds no API, worker or DB adapter.

## Design artifacts

- [research.md](research.md): resolved decisions and rejected alternatives.
- [data-model.md](data-model.md): immutable values, relationships, validation and decision lifecycle.
- [contracts/](contracts/): DRAFT V1 schemas, codes and examples.
- [quickstart.md](quickstart.md): reproducible local/real-gate validation.
- [traceability.md](traceability.md): FR → design → test → evidence/checkpoint.

## Delivery sequence

1. Register DRAFT schemas/examples and consumer expectations; no runtime exposure.
2. Implement framework-free enums, IDs, bindings, filters, profiles, budgets and errors.
3. Implement filter intersection/capability coverage and exact-anchor validation.
4. Implement STRUCTURED/LINEAGE rules plus ambiguity/non-plan decisions.
5. Implement DAG, budget allocation, stable IDs/fingerprint and validation.
6. Add public DTO mapping and public-context adapters.
7. Prove CP02 local candidate with unit/contract/security/architecture/property/performance fixtures.
8. Add text rules behind gates; prove CP03 locally, then on real dependencies.
9. Add graph rules; keep CURRENT/missing mention path gated; prove CP04 only after producer evidence.
10. Integrate with M01/M03-M07; prove required/optional semantics and one-SHA CP06 evidence.
11. Update registry/checkpoints only with actual evidence; fake pass never becomes PASS.

## Risks and rollback

- **Rule drift**: pin rule checksum and compare golden normalized plans.
- **Authorization widening**: intersection only; unsupported predicate fails.
- **Sensitive fingerprint**: hash safe semantic tags/IDs only, never raw query/denied values.
- **Budget starvation**: return non-plan, never impossible DAG.
- **Profile drift**: exact roots/checksums; disable mode instead of model substitution.
- **Graph mismatch**: disable CURRENT and keep `DocumentMention -> Order` unsupported.
- **Consumer mismatch**: capability stays off until producer/consumer tests pass.
- **Rollback**: disable M02 composition capability and retain contracts/evidence; no persistent state
  or destructive migration exists.
- **Performance miss**: report failure and optimize without weakening authorization/determinism/bounds.
