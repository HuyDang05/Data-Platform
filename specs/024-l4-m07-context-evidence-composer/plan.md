# Implementation Plan: L4-M07 - Context & Evidence Composer

**Branch**: `024-l4-m07-context-evidence-composer` | **Date**: 2026-11-22 | **Spec**: [spec.md](./spec.md)

**Acceptance checkpoints**: L4-CP00, L4-CP02, L4-CP03, L4-CP04, L4-CP05 and L4-CP06. This plan does not change their status.

## Summary

Create one stateless, framework-free `context_evidence_composer` module. A single `ComposeEvidence`
use case validates the M02 plan, M08 authority and exact M03-M06 public results; canonicalizes typed
evidence; validates snapshot, policy and integrity; deduplicates exact identities; maps assertions to
support and citations; preserves conflicts; selects honest status; orders and fingerprints the result;
then returns a provisional context to M08 POST and M01.

M07 performs no retrieval, RRF, persistence, cache, retry, policy decision, public serialization or
business inference. M04 remains the single RRF owner. Pointer-only semantic content, missing graph-edge
evidence, incomplete lineage authority, the unaccepted M08 context and absent POST handoff remain
explicit capability gates rather than being repaired through private imports or guessed fields.

## Constitution check

- [x] One owning module and no feature-first package: `layer4.context_evidence_composer` owns M07.
- [x] Versioned contract precedes implementation: compose-request and composed-context V1 are Phase 1 outputs.
- [x] Domain remains framework-free: identity, evidence, assertion, conflict, status and fingerprint rules have no framework/store dependency.
- [x] Cross-module access uses public contracts only: M02-M06 and M08 enter through V1 adapters.
- [x] Data/migration ownership is explicit: M07 owns no schema, table, migration, durable state or cache.
- [x] Secrets, tenant scope, retries and audit are designed: fail closed; no fetch/retry; diagnostics exclude content, PII, vectors and denied IDs.
- [x] Verification and evidence gates are defined across CP00-CP06.

**Post-design re-check**: PASS. No constitution exception is requested. Capability remains disabled
until producer/consumer acceptance and applicable real-store evidence pass.

## Technical context

**Runtime/dependencies**: Python 3.12.11; Pydantic 2.13.5; jsonschema 4.25.1; pytest 9.1.1;
pytest-cov 7.1.0; Ruff 0.16.6; mypy 2.3.1. No new runtime dependency.

**Storage/migration namespace**: None. M07 is request-local; it persists neither contexts nor
fingerprints and has no independent cache.

**External systems**: in-process versioned public contracts from M02, M03, M04, M05, M06 and M08.
There is no outbound infrastructure port; adapters translate public DTOs into domain values and back.

**Performance budgets**: no standalone invented SLO. Measure composition and POST separately inside
existing Layer 4 targets: structured/lineage p95 <=1 s and full hybrid p95 <=3 s. Honor the remaining
plan deadline. One hundred identical replays must retain IDs, order, status and fingerprint.

**Compatibility strategy**: V1 rejects unknown fields, major versions and contradictory envelopes.
Changes to identity, support/citation semantics, status, disposition, redaction address, score or
locator meaning require V2. Optional safe diagnostics stay V1 only with consumer tests.

## Architecture and responsibilities

`ComposeEvidence` executes this deterministic sequence:

`RECEIVED -> VALIDATING_AUTHORITY -> VALIDATING_RESULTS -> CANONICALIZING -> DEDUPLICATING ->
MAPPING_SUPPORT -> GROUPING_CONFLICTS -> DECIDING_STATUS -> ORDERING_FINGERPRINTING -> TERMINAL`.

Policy, integrity, deadline and required-dependency guards terminate before factual content is
released. M07 never maps those failures to NO_MATCH.

Boundary translators are `M02PlanAdapter`, `M08ContextAdapter`, `M03StructuredAdapter`,
`M04SemanticAdapter`, `M05GraphAdapter`, `M06LineageAdapter` and a disabled-until-accepted
`M08PostHandoffAdapter`. There are no retrieval or hydration ports.

## Concrete structure

```text
src/data_platform/layer4/context_evidence_composer/
|-- __init__.py
|-- README.md
|-- composition.py
|-- domain/
|   |-- errors.py
|   |-- values.py
|   |-- identity.py
|   |-- evidence.py
|   |-- assertions.py
|   |-- conflicts.py
|   |-- status.py
|   |-- canonicalization.py
|   `-- fingerprint.py
|-- application/
|   |-- ports.py
|   `-- compose_evidence.py
|-- public/v1/
|   |-- common.py
|   |-- request.py
|   |-- context.py
|   `-- __init__.py
`-- adapters/
    |-- m02_plan.py
    |-- m03_structured.py
    |-- m04_semantic.py
    |-- m05_graph.py
    |-- m06_lineage.py
    |-- m08_context.py
    `-- m08_post.py

tests/layer4/{unit,contract,security,architecture,integration,performance}/context_evidence_composer/
specs/024-l4-m07-context-evidence-composer/{spec,plan,research,data-model,quickstart,traceability}.md
specs/024-l4-m07-context-evidence-composer/contracts/
integration/layer4/evidence/{CP00,CP02,CP03,CP04,CP05,CP06}/
```

## Key design decisions

- One compose request and one provisional context; M07 never publishes the client response.
- Full versioned evidence identity is the only dedupe key; immutable disagreement is integrity failure.
- M04 fusion proof is validated and preserved; M07 imports no fusion algorithm.
- Claim-support and template profiles are mandatory, versioned and fail closed for unknown kinds.
- Assertion, support, citation and source are explicit typed objects rather than embedded prose.
- Conflicts group by org/scope/binding/subject/predicate and overlapping validity; scopes never cross-support.
- Typed redaction paths address every sensitive copy; M08 masks and M01 recalculates public status.
- Canonical JSON UTF-8 plus SHA-256 produces portable deterministic IDs/fingerprints.
- Capability is disabled by default; missing producer data stays an explicit gap.

## Design artifacts

- `research.md`: decisions, rationale, alternatives and producer blockers.
- `data-model.md`: request-local entities, relationships, validation and transitions.
- `contracts/`: strict V1 schemas, examples and dependency ledger.
- `quickstart.md`: reproducible validation guide.
- `traceability.md`: FR/AC to design, tests and checkpoints.

## Delivery sequence

1. Freeze and register both V1 contracts, examples and D-01..D-08 dependency gates.
2. Implement framework-free values, identities, evidence, assertions, conflicts, decisions and fingerprints.
3. Implement `ComposeEvidence` and pure translator/handoff protocols.
4. Add M02-M06/M08 adapters only for accepted public versions; leave gaps disabled.
5. Wire a capability-disabled facade; add no API, worker, storage or migration.
6. Add unit, contract, security, architecture, integration-candidate and performance tests for AC01-AC21.
7. Run real CP02-CP06 lanes on one immutable SHA and enable only accepted capabilities.

This follows Contract -> Domain -> Application/Ports -> Adapters -> Disabled composition -> Tests ->
Real evidence.

## Verification and evidence gates

- **CP00**: schemas/examples, ownership, compatibility and dependency ledger pass review and tests.
- **CP02**: real structured+lineage Customer/Order/Ticket proves support or insufficient evidence,
  snapshot/policy consistency, omissions and seven field states.
- **CP03**: M04 handoff proves pointer-only behavior, score preservation and one producer fusion.
- **CP04**: M05 handoff proves direction/identity and prevents node evidence supporting an edge.
- **CP05**: compound composition proves dedupe, conflict, conditional wording, failure semantics and POST addressability.
- **CP06**: real four-modality/current-pinned/revoke-policy/outage E2E, 100 replay checks, leak scan,
  quality gates and p50/p95 breakdown on one SHA.

Evidence records include SHA, dirty state, environment/service versions, fixture/corpus identity,
policy/manifest/profile roots, exact command/result, timing and owner. Fake/SQLite evidence remains a
local candidate.

## Risks and rollback

| Risk | Mitigation and verification |
| --- | --- |
| Producer drift or divergent M08 contexts | Strict version/checksum validation; breaking semantics require V2. |
| M07 re-fuses or reinterprets score | M04 fusion-proof tests and forbidden-import scan. |
| False dedupe | Full versioned identity; immutable conflicts reject atomically. |
| Related text/path becomes fact | Claim profiles, wording-strength tests and no free-form generation. |
| Missing edge evidence is hidden | Explicit gap; no node-evidence substitution. |
| Pointer-only candidate is privately hydrated | No fetch port/infrastructure; architecture test. |
| POST changes content but status is stale | Accepted M07->M08->M01 handoff tests final-status recalculation. |
| Policy/head changes after composition | M06/M08 revalidation discards provisional context; no cache. |
| Sensitive copy survives | Typed redaction addresses and nested canary scan. |
| Runtime determinism drifts | Canonical JSON/SHA-256 golden vectors and 100 replays. |

Rollback is configuration-only: disable M07 capability/producer version and return a safe
NOT_READY/UNSUPPORTED path through M01. There is no data, migration or cache rollback.
