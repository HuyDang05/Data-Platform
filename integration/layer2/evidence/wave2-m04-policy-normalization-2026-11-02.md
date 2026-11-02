# Wave 2 — L2-M04 policy-driven normalization evidence — 2026-11-02

## Scope

- Worktree baseline inspected at `9745318f93cff5d4c9722cce29e0e97607ddc57c`; Wave 1 changes remain uncommitted and were preserved.
- No commit or push was performed.
- Wave 1 precondition suite: 26 passed.
- Runtime policy resolution is fail-closed through `SqlPolicyRegistry`; the development catalog is explicit test/development wiring only.

## Capability audit and implementation

| Capability | Before Wave 2 | Runtime/persistence/UI evidence |
|---|---|---|
| Policy and mapping contracts | Exported, runtime hard-coded | Immutable SQL drafts/activation/history/assignments; executor resolves exact assignment |
| Canonical schema | Identity only | Mapping draft materializes immutable canonical field schema and activates it with mapping |
| Typed normalization | Unit helpers only | Runtime dispatch covers text, identifier, email, phone, temporal, numeric, money, quantity, enum and structured BSON |
| Null semantics | Domain classifier only | Runtime outputs distinct missing/null/empty/unknown/invalid/redacted/valid states |
| Observations and lineage | Mostly empty roots | Checksum-only observations, transformation events and lineage edges are persisted |
| Schema drift | No cross-run baseline | Candidate/baseline persistence, added/removed/type/mixed findings, explicit accept/reject |
| Duplicates | Domain helper only | Same-tenant/source/asset composite-key groups, member persistence and review observations; no merge |
| Documents | Text wrapper | Policy-normalized elements retain order, hierarchy, table coordinates and exact source citation IDs |
| Output versions | Always version 1 | Append-only lineage receipts, idempotent replay, successor version and predecessor ID |
| Management | No M04 governance view | Policy/assignment/baseline/observation/duplicate APIs and Layer 2 Normalization page |

Hard-coded `mongodb-pass-through-v1`, `mongodb-lossless-v1`, and
`document-representation-v1` are absent from the executor. Unknown source paths generate
`UNMAPPED_FIELD`; raw values are not stored in event/observation projections.

## Deterministic example

Development customer policy `development-normalization@1.0` and its mapping produce:

| Source value | Canonical result | Field checksum | Transformation event |
|---|---|---|---|
| `"  KH-0001 "` | `customer_code = "KH-0001"` | `ab0cb291563dd73ea35303e272905204c1acc5d093b0f1785bb676632b191a2e` | `7b889a885a167e5a34302c45cd16b67eef109dd06e6635a0e17e1d992581ffc1` |
| `"An.Nguyen@GMAIL.COM"` | `email = "An.Nguyen@gmail.com"` | `3b1fc6b89cd030748c3c737853e0008078351e473279de44309d4d0fd602ac5c` | `fbb829a0a59791f1d4d64e82f1de080931cf48687ef045bf328fcb67c7e5e66b` |
| `"0912 345 678"` | `phone = "+84912345678"` | `e6b34ff99088f2df546f1a57ed392b693858e2a7826db7a36c9fedfc3085bece` | `82d7ec60f40755d83272da2f89cc95d7a13308f1686900ffaaa5f308be579d25` |
| `"2026-10-30T15:30:00+0700"` | instant `2026-10-30T08:30:00Z` | `35b5348e5801c294de65a238cb244680ec76549b1de1febec4abd9a85888c023` | `c8059dee51becdd3ff590e0a79a87f07163dfd2c89e63f102fa87b538868b961` |

Each event has two ordered edges: source evidence → event → normalized field. Invalid email
becomes `INVALID` with stable `INVALID_FORMAT`; the raw email text is absent from the observation.
Record/artifact output checksums are computed from immutable input binding, policy binding, version,
field checksums, observation root and duplicate annotations and are replay-equal in the 501/1,001
record runtime tests.

For the deterministic 501-record fixture, the first record has output ID
`4072086aadc769928f9596182ac823eea2d4125241e53280fe7a5c017d9cb3a5`, output checksum
`8694577d184619b73fd6b49c4863f081fb19479c94f79e255bf6a736a81dea78`, lineage root
`adaeeec241219581bd9d92b7f18976e159bbfcb0fec9b9d4d6247af92697d0ed`, and observation root
`b66886228998e84970e5843a3ddc8c7b6c21e6975e95eb83a1678fda2e8c45d6`.

A normalized document element retains `source_document_element_id`,
`source_citation_locator_id`, reading order, parent, row/column and extracted-text checksum. It does
not perform semantic mention or relation extraction.

## Verification

| Gate | Result |
|---|---|
| Wave 1 acceptance precondition | 26 passed |
| Layer 2 + Layer 5 Python regression | 345 passed, 3 skipped, 0 failed |
| Focused Wave 2 runtime/domain/API | 33 passed, 0 failed |
| Migration/foundation | 9 passed, 0 failed |
| Frontend tests | 41 passed, 0 failed |
| Frontend lint/typecheck/build | passed; build emitted only bundle-size/vendor-comment warnings |
| Python Ruff and mypy on changed M04/L5 surfaces | passed |
| Contract verification | passed |

The three Python skips are existing provider-dependent cases. FastAPI/Starlette emitted two
deprecation warnings. Vitest/JSDOM emitted unsupported pseudo-element/canvas notices; tests passed.

## Honest boundary

This is local deterministic Wave 2 evidence, not a production-readiness claim. PostgreSQL/live
provider/load evidence belongs to Wave 4. Cross-source entity resolution, survivor selection and
canonical entity creation remain Wave 3 responsibilities. M04 duplicate handling is annotation-only.
