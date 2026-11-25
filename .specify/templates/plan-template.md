# Implementation Plan: [MODULE ID — NAME]

**Branch**: [branch] | **Date**: [DATE] | **Spec**: [link]

## Summary

[Technical approach and owned outcome.]

## Constitution check

- [ ] One owning module and no feature-first package
- [ ] Versioned contract precedes implementation
- [ ] Domain remains framework-free
- [ ] Cross-module access uses public contracts only
- [ ] Data/migration ownership is explicit
- [ ] Secrets, tenant scope, retries and audit are designed
- [ ] Verification and evidence gates are defined

## Technical context

**Runtime/dependencies**: [versions or N/A]
**Storage/migration namespace**: [owner/schema/head]
**External systems**: [adapter and protocol]
**Performance budgets**: [measurable]
**Compatibility strategy**: [additive/new version/migration]

## Concrete structure

```text
src/data_platform/[layer]/[module]/
tests/[layer]/[test-type]/
specs/[module-id]/
docs/integration/[layer]/
```

## Design artifacts

- `research.md`: decisions and rejected alternatives
- `data-model.md`: owned state and invariants
- `contracts/`: reviewed machine-readable contracts
- `quickstart.md`: reproducible verification
- `traceability.md`: requirement → code → test → evidence

## Delivery sequence

Contract → Domain → Application/Ports → Infrastructure/Adapters → API/Worker → Tests → Evidence

## Risks and rollback

[Failure modes, data safety, rollout/rollback and removal of temporary compatibility.]
