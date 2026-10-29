# Implementation Plan: L2-M04 — Data Cleaning & Normalization

**Branch**: `009-data-cleaning-normalization` | **Date**: 2026-10-28 | **Spec**: [spec.md](spec.md)

## Summary

Build L2-M04 as the sole owner of deterministic representation normalization for committed M02 raw
envelopes and M03 extracted documents. M04 resolves exact upstream typed references through new
owner-public M02/M03 artifact-reference resolvers, binds immutable policy/mapping versions, applies
closed value-state and transformation rules, and seals `NormalizedRecordV1` or
`NormalizedArtifactV1` with an auditable lineage root. Unit output stays private until output,
events, observations and checkpoint commit together.

Same-policy redelivery reuses one semantic effect; new-policy replay creates append-only successor
output. Within-source duplicate assessment is annotation-only. No path guesses missing evidence,
merges across sources, invokes an LLM, imports upstream internals or writes production Layer 3.

## Constitution check

### Pre-design gate

- [x] One owner: behavior/state lives under `layer2/cleaning_normalization`; additive M02/M03
  resolver changes remain owner-module changes.
- [x] Strict versioned contracts precede implementation and block runtime work.
- [x] Domain stays framework-free; libraries, SQL, broker and content storage remain behind ports.
- [x] Cross-module access uses M01/M02/M03 public contracts only; no private lookup.
- [x] Data ownership is `layer2_processing.m04_*`, revision `l2m04_0001` after `l2m03_0001`.
- [x] Tenant scope, PII/body exclusion, bounded retries, atomic checkpoints and audit are designed.
- [x] Contract, unit, migration, recovery, security, performance, architecture and CP evidence gates
  are defined.

No constitutional exception is required.

### Post-design gate

- [x] Owner-public resolvers close the generic M01 artifact gap without internal queries or a
  breaking M01 contract change.
- [x] Closed field states, typed canonical values and deterministic lineage precede storage design.
- [x] SQL carries tenant-first metadata/indexes only; values use an M04 content-addressed port.
- [x] Same-policy dedupe, new-policy replay and complete-only visibility are explicit.
- [x] Local fixtures, live upstream evidence, production storage and CP claims remain distinct.

## Technical context

**Runtime/dependencies**: Python `3.12.11`; existing Pydantic `2.13.5`, SQLAlchemy `2.0.52`,
Alembic `1.19.2`, Celery `5.6.3`; add pinned `idna==3.20`, `phonenumbers==9.0.41` and
`tzdata==2026.5`. Use stdlib `unicodedata`, `decimal` and `zoneinfo`; no LLM, locale guesser,
currency-rate service or generic unit-conversion dependency.

**Storage/migration namespace**: PostgreSQL `layer2_processing.m04_*`; revision
`l2m04_0001_cleaning_normalization` after `l2m03_0001`; M04 content-addressed field/unit/root store
behind ports. Local content is development/checkpoint-only and forbidden in production.

**External systems**: M01 `ProcessingStepCommandV1(NORMALIZE_DATA)` and status; M02 raw-batch
resolver/reader; M03 extraction resolver/reader; M05/M06/M07/M08 consume sealed pages through
`NormalizationBatchReaderV1` protocol fixtures until their owners implement consumers.

**Performance budgets**: 500 fields/elements and 8 MiB canonical bytes per unit/page; 1,000 source
fields per record, depth 64, 1 MiB text field, 10,000 events/observations and duplicate candidates
per batch; 30 seconds per unit; maximum 4x canonical expansion; whole job within M01 deadline.

**Compatibility strategy**: preserve M01 v1 and existing M02/M03 readers; add owner-public artifact
resolvers returning existing typed references. M04 starts strict `1.0`; field-state/value/output/
identity/lineage meaning changes require a new major. Safe additive provenance requires a registered
minor and shared fixtures.

## Concrete structure

```text
src/data_platform/layer2/cleaning_normalization/
├── public/v1/{common,policies,values,lineage,observations,outputs,checkpoints,reader,registry}.py
├── domain/{canonicalization,bindings,values,normalizers,mapping,lineage,duplicates,sessions,checkpoints,errors}.py
├── application/
│   ├── commands/{consume_step,resolve_input,normalize_next_unit,seal_batch,recover_normalization}.py
│   ├── queries/read_normalized_page.py
│   └── {authorization,models,status}.py
├── ports/{upstream,policies,persistence,content,messaging,runtime,audit}.py
├── infrastructure/
│   ├── normalizers/{text,identifiers,temporal,numeric}.py
│   ├── db/{models,repositories,unit_of_work,projections}.py
│   ├── content/local.py
│   ├── messaging/
│   └── {upstream_readers,policy_catalog,recovery}.py
├── workers/
└── composition.py

src/data_platform/layer2/{database_api_mcp_ingestion,document_extraction}/public/v1/  # owner resolvers
migrations/layer2/versions/l2m04_0001_cleaning_normalization.py
tests/layer2/{contract,unit,integration,security,performance}/cleaning_normalization/
tests/layer2/e2e/checkpoints/test_cp_l2_02_m04_*.py
specs/009-data-cleaning-normalization/
integration/layer2/evidence/
```

## Design artifacts

- [research.md](research.md): normalization, dependency, contract-gap, lineage and replay decisions.
- [data-model.md](data-model.md): public values, aggregates, states, identity and commit rules.
- [contracts/](contracts/): strict Draft 2020-12 M04 boundary schemas and examples.
- [quickstart.md](quickstart.md): reproducible validation and honest checkpoint gates.
- [traceability.md](traceability.md): requirements to planned ownership/tests/evidence.

## Delivery sequence

1. Add M02/M03 owner-public reference resolvers and producer/M04 consumer fixtures.
2. Define M04 policy/value/lineage/observation/output/checkpoint/reader contracts and examples.
3. Implement framework-free canonicalization, closed states, exact normalizers, mapping/lineage,
   duplicate annotation, session and checkpoint invariants.
4. Implement command dedupe, typed input resolution, unit normalization, seal, recovery,
   complete-only reader and reference-only status behind ports.
5. Add `l2m04_0001`, tenant-first append-only repositories, content staging and atomic transactions.
6. Add pinned text/phone/time adapters, upstream adapters, policy catalog, messaging and recovery.
7. Register module-local workers/composition while global runtime stays closed.
8. Run contract/golden/unit/migration/crash/security/performance/architecture/boundary tests.
9. Record exact evidence and update registries without over-promoting CP-L2-01/02.

Mandatory order: Contract → Domain → Application/Ports → Infrastructure/Adapters → Worker/Surface
→ Tests → Evidence.

## Risks and rollback

| Risk | Mitigation / blocking gate |
| --- | --- |
| Generic M01 artifact lacks typed reader binding | Add M02/M03 public resolvers first; refuse unresolved artifacts |
| Library/data upgrade changes output | Pin dependency/data version in policy checksum; new policy/version and golden diff |
| Null states collapse or false-valid values appear | Closed unions and negative golden vectors; no implicit defaults |
| Lineage/event explosion | Count/byte/depth/expansion bounds; content-addressed units and sealed roots |
| PII/raw body leaks through events | Events carry checksum/reference only; canaries across SQL/status/log/audit |
| Crash exposes incomplete output | Private staged units; atomic metadata/checkpoint; terminal root gates read |
| Same-policy replay duplicates output | Semantic key includes upstream/policy checksums; fence/revision CAS |
| M04 drifts into M05 ownership | Duplicate assessment annotate-only/source-scoped; architecture assertions |
| Local content mistaken for production | Production composition rejects it; activation remains closed |

Rollback stops new claims, drains/expires leases and preserves policy/output/lineage/checkpoint
history. Correct forward or publish a new policy version; never delete history, reset checkpoints,
rewrite upstream evidence or silently revert dependency/data versions.
