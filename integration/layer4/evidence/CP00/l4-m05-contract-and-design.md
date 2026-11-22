# L4-M05 CP00 contract and design evidence

Recorded 2026-11-22 against baseline `10a3e656df5bfec0510323ef6022e33efe5aaec6` with a dirty
worktree. This is DRAFT/local compatibility evidence only; it is not runtime publication or a real
checkpoint PASS.

## Implemented contracts

| Contract | Schema SHA-256 | Runtime parity |
| --- | --- | --- |
| `data-platform.l4.m05.graph-execution.v1` | `47be44c7d9218c5af6c9547dd3d527df2cf05586c4cc3b47cf34e7b63323080e` | Pydantic strict/immutable DTO and JSON Schema examples PASS |
| `data-platform.l4.m05.graph-result.v1` | `11a8a6a305426e4facc6acfd4e05ecc3910ef839e184cbef135909be46c0a4c7` | Pydantic strict/immutable DTO and JSON Schema examples PASS |

The contracts reject unknown fields/major versions, require an exact tagged NEIGHBORS/PATH
directive, enforce exact CURRENT/PINNED bindings, keep cursors disabled without a signed full-context
profile and make missing edge evidence explicit.

## Verification

- `python -m ruff check ...`: PASS for M05 source and tests.
- `python -m mypy ...`: PASS for 45 M05 source/test files.
- Targeted pytest without coverage: 50 passed.
- M05-only coverage lane: 50 passed; 86.05% branch-aware coverage; threshold 85% PASS.

## Open producer decisions

M02 tagged directive acceptance, CURRENT response attestation, total M08 PRE_TRAVERSAL mapping,
PINNED audit handoff, public edge evidence, complete node artifact identity, signed cursor binding,
DENIED normalization and real L3-M03/L3-M04/Neo4j evidence remain unaccepted. Composition therefore
stays disabled by default and returns NOT_READY with zero graph calls.
