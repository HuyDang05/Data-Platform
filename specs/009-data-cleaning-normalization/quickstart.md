# Quickstart Validation — L2-M04 Data Cleaning & Normalization

This document is the planned verification path. It does not claim that M04 is implemented or that
CP-L2-01/CP-L2-02 passes.

## Prerequisites and planned commands

From the repository root, use Python 3.12 and the project development environment. After the
implementation phase creates the named suites, the reproducible gate is:

```powershell
python -m pytest tests/layer2/contract/cleaning_normalization -q
python -m pytest tests/layer2/unit/cleaning_normalization -q
python -m pytest tests/layer2/integration/cleaning_normalization -q
python -m pytest tests/layer2/security/cleaning_normalization tests/layer2/performance/cleaning_normalization -q
python -m pytest tests/layer2/e2e/checkpoints -k "m04 or cp_l2_02" -q
python -m pytest tests/architecture/test_boundaries.py tests/layer2/test_foundation.py -q
```

Expected outcome: all selected tests pass; the migration chain has one Layer 2 head at
`l2m04_0001`; repeated input with the same immutable policy returns the same sealed effect; no test
marks CP-L2-01 or CP-L2-02 complete solely from local fixtures. These commands are intentionally not
run during planning because the M04 suites do not exist until implementation.

## 1. Static contract gates

1. Parse every file under `contracts/` as Draft 2020-12 JSON Schema.
2. Validate each object in the example bundle against its matching `$defs` entry.
3. Run producer/consumer fixtures for M02 raw resolution, M03 document resolution, M01 status, and
   the M04 batch reader. Reject unknown properties and incompatible major versions.
4. Mutate organization, artifact version/checksum, manifest/asset/document identity, policy
   checksum, state/value pairing, citation and output checksum; each mutation must fail binding or
   produce a distinct semantic identity.

## 2. Determinism and semantic golden matrix

Run the same immutable input twice with the same pinned policy/runtime data and assert byte-identical
field, event, observation, lineage, output and root checksums. Repeat with reordered JSON object keys,
delivery order and worker assignment; results remain identical. A policy/dependency/data-version
change must create an append-only successor, never rewrite history.

Golden vectors cover:

- NFC/NFKC, combining characters, whitespace modes and locale-independent case handling;
- email IDNA, phone region evidence, customer codes and leading zeros;
- date order ambiguity, named zones, DST gaps/overlaps, exact decimals, currency and affine units;
- every closed state, including empty subtypes, invalid, redacted and explicit null;
- enum mapping, derived contributors, new/missing/type-changed fields and review observations;
- raw records plus document headings, paragraphs, tables/cells, reading order and citations.

No invalid or ambiguous vector may become a plausible `VALID` value without explicit policy evidence.

## 3. Idempotency, recovery and visibility

For raw input, crash before/after content staging and every record checkpoint. For document input,
crash before/after each upstream page and element reading order. Resume with the exact binding and
assert one semantic output, no duplicate events, and an unbroken lineage/unit chain.

Deliver the same command 100 times concurrently. Only one effect may seal. Replay under a new policy
must create a new output linked to its predecessor. Simulate timeout, lease loss, stale fence,
out-of-order page, corrupt staged bytes and status retry. Before terminal seal, public reads must
return no complete batch; after seal, every page must bind the expected root.

## 4. Persistence and migration

Upgrade an empty database and a copy at `l2m03_0001`; re-run the upgrade and verify only
`layer2_processing.m04_*` is added. Validate tenant-first indexes, uniqueness for semantic effects,
append-only history, compare-and-swap fences and metadata/outbox atomicity. Production composition
must refuse the local content adapter.

## 5. Safety, bounds and ownership

Exercise field/count/byte/depth/text/event/observation/duplicate/deadline/expansion limits at
`limit-1`, `limit`, and `limit+1`. Seed PII/body/secret canaries and search SQL, logs, traces, audit,
status and exceptions; only opaque checksums/references may appear. Assert M04 imports public M01/M02/
M03 contracts only, never calls an LLM, never merges cross-source entities and never writes Layer 3.

## 6. Honest evidence gate

Record exact commands, environment, fixtures, policy checksums and artifact roots. Fixture-only runs
prove contract compatibility, not live infrastructure. CP-L2-01 remains an upstream integration
checkpoint; CP-L2-02 may advance only after its full owner/consumer, deterministic end-to-end,
migration/recovery, security/bounds and required live-environment evidence is independently met.
