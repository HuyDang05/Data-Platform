# Implementation Plan: L4-M08 - Access Policy Enforcement

**Branch**: `025-l4-m08-access-policy-enforcement` | **Date**: 2026-11-22 | **Spec**: [spec.md](spec.md)
**Baseline**: local and latest locally fetched `origin/main` at `3604c9ce2c06f9080cc151a811e6aa103a2dd54e`

## Summary

Create one `data_platform.layer4.access_policy` module with a framework-free enforcement kernel and
strict V1 contracts. M08 reads a server-owned policy snapshot, performs PRE authorization and
non-widening filter intersection, issues an immutable request-bound context, gates producers on
pre-limit/top-k/path proof, checks hits before M07, transforms M07's provisional graph through
address-driven POST mask/drop, and revalidates policy plus snapshot authority before M01 release.

The first local lane uses a deterministic immutable PoC policy catalog behind a port because Layer 5
has no access-policy reader. It is fixture-scoped, checksum-verified and deny-by-default; it is not a
policy administration service. Cache remains absent. M01 owns the one whole-request retry.

## Constitution check

- [x] One owning L4-M08 module; identity, administration, orchestration, retrieval and composition remain with their owners.
- [x] JSON Schemas/examples and producer-consumer decisions precede implementation.
- [x] Domain policy, grants, filters, decisions and redaction graph remain framework-free.
- [x] Cross-module access uses public contracts and ports only; no private store/DTO import.
- [x] M08 owns no database schema; the PoC seed is immutable configuration behind a read port.
- [x] Tenant binding, fail-closed errors, deadlines, bounded retry and safe audit are explicit.
- [x] Fake/local evidence stays local candidate; same-SHA real gates remain required.

**Post-design evaluation**: PASS. No constitutional exception is required. Producer gaps become
`UNSUPPORTED`/`NOT_READY` decisions with zero-call fallbacks, not private workarounds.

## Technical context

**Runtime/dependencies**: Python 3.12.11; Pydantic 2.13.5; pytest 9.1.1; jsonschema 4.25.1;
ruff 0.16.6; mypy 2.3.1. No new dependency.

**Storage/migration namespace**: none. M08 V1 state is immutable and request-scoped. Policy
administration/retention stay with Layer 5. The PoC catalog has no write or management API.

**External systems**: verified principal from identity/M01; Layer 5 target policy reader or PoC
adapter; M01 orchestration; M02-M06 consumers/producer proofs; M07 `ComposedContextV1`; M06/L3-M04
snapshot revalidation; M01 audit transport/public error mapping.

**Performance budgets**: 1-4 scopes; <=100 identifiers per dimension/field rules; <=64 obligations;
<=20 capability proofs; <=500 hit decisions; <=5,000 redaction actions. POST is indexed O(n) and
deadline-aware. M08 requests at most one whole retry. Cache is disabled. CP06 measures p95 targets.

**Compatibility strategy**: strict V1 DTOs reject unknown fields/states. M08 owns one canonical
context; explicit lossless adapters feed M02-M07 DRAFT shapes and reject unrepresentable obligations.
Boundary adapters normalize checksum conventions. Additive safe diagnostics need tests; decision,
filter, action, status or retry meaning changes require V2. Replacing the PoC reader requires locked-
fixture decision parity plus revoke-race evidence.

**Resolved unknowns**: none inside M08 after Phase 0. Missing cross-owner producer capability remains
disabled instead of becoming an implementation assumption.

## Key technical decisions

1. Separate `PreAuthorize`, `EvaluateCapabilities`, `AuthorizeHits`, `EnforcePost` and
   `RevalidateAuthority`; M01 sequences them and owns retry.
2. Read one immutable policy snapshot then evaluate locally for deterministic version-bound rules.
3. Use finite allowlists and versioned row/mask refs; never executable predicate text.
4. Fingerprint all authority-bearing context fields and bind one request/attempt.
5. Capability proof binds producer contract/checksum, dimension and limiting stage; non-SUPPORTED
   mandatory proof blocks I/O.
6. Hit checks consume metadata only and never hydrate, rerank, recount or repair results.
7. POST creates a new immutable projection, verifies RFC 6901 addresses, applies deepest-first
   deterministic actions, repairs the support graph and never strengthens assertions.
8. Successful POST is only a release candidate; final policy/snapshot revalidation is mandatory.
9. Change requests a whole retry; revoke/unverifiable authority denies; attempts never mix.
10. M08 returns an allowlisted audit projection to M01; domain code never logs payloads.
11. V1 has no cache, direct route, persistence or transport bypass.

## Concrete structure

```text
src/data_platform/layer4/access_policy/
├── README.md
├── composition.py
├── domain/{values,policies,grants,filters,decisions,capabilities,hits,redaction,revalidation,audit,fingerprints,errors}.py
├── application/{ports,pre_authorize,evaluate_capabilities,authorize_hits,enforce_post,revalidate_authority}.py
├── adapters/{poc_policy_catalog,m02_context,m03_context,m04_context,m05_context,m06_context,m07_post,snapshot_revalidation}.py
└── public/v1/{common,policy,authorization,capability,hit,post,revalidation,audit}.py

tests/layer4/{unit,contract,integration,security,architecture,e2e,performance}/access_policy/
specs/025-l4-m08-access-policy-enforcement/{plan.md,research.md,data-model.md,contracts/,quickstart.md,traceability.md}
integration/layer4/{contract-registry.md,checkpoints.md,evidence/CP00,evidence/CP01,evidence/CP02,evidence/CP03,evidence/CP04,evidence/CP05,evidence/CP06}
```

## Design artifacts

- [research.md](research.md): architecture, policy source, compatibility, POST and race decisions.
- [data-model.md](data-model.md): immutable entities, relationships, invariants and transitions.
- [contracts/](contracts/): strict DRAFT V1 JSON Schemas and interface mapping.
- [quickstart.md](quickstart.md): reproducible local and real-gate validation lanes.
- [traceability.md](traceability.md): FR/AC to components, tests and checkpoint evidence.

## Delivery sequence

1. Register/review DRAFT schemas, examples and producer capability matrix at CP00.
2. Implement framework-free domain and five use cases with deterministic fakes.
3. Add strict public DTO/schema parity and governed PoC policy adapter; keep runtime disabled.
4. Add lossless M02-M07 adapters, zero-call capability gates and hit checks.
5. Add M07 address-driven POST, support/status repair and leak tests.
6. Add policy/M06 revalidation, one-retry handoff and safe audit projection.
7. Record CP01 local candidate only.
8. Run CP02-CP05 only after each producer/handoff contract is accepted.
9. Run CP06 real four-store/revoke/transport/leak/performance gates on one SHA before serving.

## Risks and rollback

- **Policy authority absent**: PoC is local candidate only; real capability remains disabled.
- **Lossy consumer mapping**: reject adapter and disable modality; never strip obligations.
- **Producer filter gap**: `FILTER_UNSUPPORTED` before dispatch; never broad-read then cut.
- **M07 address gap**: withhold response; do not replace typed policy with regex scanning.
- **Policy/snapshot change**: discard attempt and request one whole retry or deny; never merge.
- **Performance miss**: keep security gates and record CP06 failure; do not add cache implicitly.
- **Module rollback**: disable M08/M01 capability, retain owner data and delete nothing.
- **Contract rollback**: retain accepted V1 and ship additive fix or V2; never weaken validation.
