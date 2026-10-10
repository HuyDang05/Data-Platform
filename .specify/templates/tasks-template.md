---
description: "Dependency-ordered module implementation tasks"
---

# Tasks: [MODULE ID — NAME]

**Input**: `spec.md`, `plan.md`, and available design artifacts.
**Rule**: Tasks follow architecture dependencies, never user-story phases.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint

- [ ] T001 [C] Add or update versioned contract in [exact path]
- [ ] T002 [P] [T] Add producer/consumer contract tests in [exact path]
- [ ] T003 [E] Record compatibility decision in [exact path]

**Checkpoint**: contract is reviewed and machine-verifiable before implementation.

## Phase 2 — Domain

- [ ] T004 [D] Implement framework-free invariants in [exact path]
- [ ] T005 [P] [T] Add domain unit tests in [exact path]

## Phase 3 — Application and ports

- [ ] T006 [A] Define application port in [exact path]
- [ ] T007 [A] Implement use case against ports in [exact path]
- [ ] T008 [P] [T] Add application unit tests in [exact path]

## Phase 4 — Infrastructure and adapters

- [ ] T009 [I] Implement adapter in [exact path]
- [ ] T010 [I] Add owned migration in [exact path]
- [ ] T011 [P] [T] Add adapter/integration tests in [exact path]

## Phase 5 — API and workers

- [ ] T012 [S] Wire public surface in [exact path]
- [ ] T013 [S] Wire composition root in [exact path]
- [ ] T014 [P] [T] Add API/worker tests in [exact path]

## Phase 6 — Verification and evidence

- [ ] T015 [T] Run formatting, lint, typing, unit, contract, architecture and security gates
- [ ] T016 [T] Run fresh migration and relevant end-to-end/performance gates
- [ ] T017 [E] Update traceability and checkpoint evidence in [exact path]

## Dependencies and parallel work

List exact task dependencies. Mark `[P]` only when tasks touch different files and consume no
incomplete artifact. Contract checkpoint blocks all implementation; evidence is last.

## Done when

- [ ] Every task has an ID, label, action and exact path
- [ ] No skipped/xfail test is counted as evidence
- [ ] All acceptance requirements map to code, tests and evidence
- [ ] DRAFT contracts are not described as published
