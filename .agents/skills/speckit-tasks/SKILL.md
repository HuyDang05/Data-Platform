---
name: "speckit-tasks"
description: "Generate dependency-ordered module tasks from SpecKit design artifacts."
compatibility: "Requires spec-kit project structure with .specify/ directory"
metadata:
  author: "github-spec-kit adapted for Data Platform"
---

## User input

```text
$ARGUMENTS
```

Consider non-empty user input before generating tasks.

## Workflow

1. Run `.specify/scripts/powershell/setup-tasks.ps1 -Json` and parse the feature directory,
   template content/path, and available documents.
2. Read complete `spec.md`, `plan.md`, the project constitution, and every available relevant
   design artifact.
3. Extract the owning module, public contracts, domain invariants, ports, adapters, surfaces,
   data/migration ownership, test requirements and checkpoints.
4. Generate `tasks.md` using the repository template and this mandatory order:
   Contract → Domain → Application/Ports → Infrastructure/Adapters → API/Worker → Tests → Evidence.
5. Validate that contracts precede consumers, domain precedes use cases, ports precede adapters,
   migrations precede dependent integration tests, and evidence is last.
6. Preserve extension hooks defined in `.specify/extensions.yml`; execute enabled unconditional
   mandatory hooks and report enabled optional hooks.

## Task format

Every task MUST be:

```text
- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path
```

Use `[P]` only for different files with no dependency on unfinished work. Do not organize work
by user story or historical feature number. Do not make tests optional when the specification
has acceptance criteria.

## Completion report

Report the tasks path, count per architecture phase, dependency checkpoints, parallel
opportunities, and confirmation that all tasks have IDs, labels and exact paths.

## Done when

- [ ] tasks.md exists and is dependency ordered
- [ ] Contract and evidence checkpoints are explicit
- [ ] Every requirement maps to at least one implementation/test/evidence task
- [ ] Extension hooks were handled
