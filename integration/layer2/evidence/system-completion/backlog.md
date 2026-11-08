# Locked integration backlog after P0

This is not a ninth feature. IDs below are integration deltas assigned to existing owners. Severity:
P0 blocks truthful runtime behavior; P1 blocks completion evidence; P2 is hardening/documentation.

## Prompt map

- **P1:** M01 composition, policy, dispatch and persistence authority.
- **P2:** M06 rule-only durable runtime, then optional model profile.
- **P3:** M07 chunking and fake/real embedding runtime.
- **P4:** M08 durable quality/review/final-publication runtime.
- **P5:** L5 trusted API, projections and UI journey.
- **P6:** real PostgreSQL/broker/object store, live provider/model bridges and recovery.
- **P7:** full browser/E2E, performance/security/coverage evidence and checkpoint decision.

## Persistence authority locked for P1

| State/effect | Sole writer | Consumer boundary |
| --- | --- | --- |
| workflow inbox/run/snapshot/step/delivery/checkpoint/effect link | L2-M01 SQL UoW | M01 public commands/status/readers |
| semantic sessions/artifacts/review application/outbox | L2-M06 SQL UoW | M06 public V1/V2 |
| chunk/embedding sessions/descriptors/shards/cache/outbox | L2-M07 SQL UoW | M07 public V1/V2 |
| quality reports/review leases/decisions/wait sets/owner effects/manifests/publication outbox | L2-M08 SQL UoW | M08 public V1/V2 and publication V3 port |
| object bytes | module adapter over the shared encrypted object-store port | immutable scoped reference/checksum only |
| Layer 5 projection | read-only public reader; no shadow dict authority | M06/M07/M08 reader ports |

Bootstrap may coordinate transactions only through these UoWs/ports. It must not import ORM rows,
issue cross-owner SQL, or turn a broker acknowledgement into a business completion.

## Gaps

| ID | Sev | Evidence path/symbol | Owner | Impact | Prerequisite | Smallest valid fix | Acceptance test | Prompt |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GAP-001 | P0 | `processing_workflow/composition.py::build_processing_workflow_composition` | M01 | Every snapshot stops at M05 | existing M06-M08 public contracts | Add an immutable versioned full-pipeline policy enabling M06/M07/M08; keep M01 state reference-only | MongoDB and Drive snapshots contain correct M06/M07 branches and one M08 gate; old policy replays unchanged | P1 |
| GAP-002 | P0 | `layer2/composition.py::Layer2FoundationComposition` | M01/composition | No runtime object can carry M06-M08 | GAP-001 and owner UoW factories | Add optional owner runtime fields and fail-closed capability gates; inject public readers/ports only | composition test rejects missing exact adapters and proves all eight components without private imports | P1 |
| GAP-003 | P0 | `bootstrap.py::task_by_module`; `worker_registry.py::LAYER2_STEP_WORKER_ROUTES` | M01/platform messaging | M01 cannot dispatch or consume M06-M08 status | GAP-002 | Register exact owner handlers/queues, extend publisher map, and feed public `ProcessingStepStatusV1` back to M01 | Celery registry/route consumer test plus redelivery proving one logical effect | P1–P4 |
| GAP-004 | P0 | M06 build function has only a test caller | M06 | Semantic logic is not executable | M04/M05 exact readers and M06 SQL UoW | Compose durable rule-only M06 first; inject exact readers, registry, encrypted content, status/review outbox | restart-safe M04→M06→M01 journey for MongoDB and Drive text fixtures | P2 |
| GAP-005 | P1 | `settings.py` has no M06 profile/model config | M06 | Model modes cannot be CONFIGURED | GAP-004 | Add secret-reference based endpoint/profile/model/tokenizer/prompt/calibration pins and separate rule-only default | missing config blocks model mode; approved test transport records immutable pins and bounded call/receipt | P2/P6 |
| GAP-006 | P0 | `chunking_embedding/composition.py::compose_m07` defaults fake + empty handlers | M07 | M07 is implementation-only | GAP-002 and M04/M06 readers | Build handlers from M07 SQL UoW, content/vector writer, tokenizer/profile registry, outbox and public reader; fake only in test/dev profile | restart-safe document chunk journey seals descriptors and returns M01 status without final publication | P3 |
| GAP-007 | P0 | `chunking_embedding/infrastructure/db/models.py` dynamic globals; mypy failures | M07 | strict gate fails; persistence types are unreliable | none | Replace dynamic table export/ambiguous session/provider types with explicit typed bindings; repair reader return types | `mypy src tests` passes; real SQLite/PostgreSQL repository tests exercise CAS/fence | P3 |
| GAP-008 | P1 | `test_real_embedding_smoke.py`; quickstart uses a different key | M07 | live claim can be faked by an env string | GAP-006 | Use one canonical profile-reference setting and actually tokenize/embed/validate/store/read a synthetic batch | missing profile BLOCKED; configured run verifies fingerprint/dimension/checksums/finite normalized vectors | P3/P6 |
| GAP-009 | P0 | `quality_review/composition.py::compose_m08` | M08 | review/publication state disappears on restart | GAP-002 | Inject `SqlAlchemyUnitOfWork` factory plus SQL repositories; remove in-memory default from non-test composition | fresh/current migration, restart, competing reviewer and head-CAS tests on PostgreSQL | P4 |
| GAP-010 | P0 | M08 route registry/dispatcher has no shared caller | M08/platform messaging | quality, owner-effect and publication outbox never run | GAP-009 | Add durable inbox/outbox consumers for the four declared operations with leases/fences/idempotency | crash boundaries prove one decision, one owner effect, one publication intent and monotonic state | P4/P6 |
| GAP-011 | P0 | `api_v2.py` response-only POST handlers | M08/L5 | HTTP success lies about effects | GAP-009/GAP-010 | Call public M08 command service; return 200 only for committed claim/lease state and 202 only with durable accepted receipt/outbox ID | API consumer test polls accepted receipt from PENDING to APPLIED/PUBLISHED; conflict/stale cases fail safely | P4/P5 |
| GAP-012 | P0 | `bootstrap.py::create_api_process`; `_principal` | L5/auth | V2 is unreachable and has no identity provider | GAP-011 | Install existing trusted auth middleware/principal adapter, set M08 runtime, then mount additive V2 router | real app TestClient proves route mount, ignores spoofed headers, tenant 404, role/scope 403 | P5 |
| GAP-013 | P0 | `layer2_quality_runtime.py::Layer2QualityRuntime` | L5/M08 | projections are process-local dicts | GAP-009 | Replace dict store with M08 public readers over durable state; keep DTO projection in L5 | write through M08 service, restart app, read same report/task/effect/manifest tenant-safely | P5 |
| GAP-014 | P1 | `Layer2Pages.tsx` future split; M08 notice in entity page | L5 UI | UI cannot show true M06-M08 lifecycle | GAP-012/GAP-013 | Generate/consume V2 client; show IMPLEMENTED/WIRED/CONFIGURED state and accepted/committed/published separately; add review actions only when allowed | component + Playwright journey with stale decision, retry, owner effect and publication polling | P5/P7 |
| GAP-015 | P1 | `scripts/dev.py::migration_check` and `ProfileConfig.compose_environment` | platform migrations | local verifier can report success while ignoring Layer 2 | existing `Layer2MigrationRunner` | Add `alembic-layer2.ini` head to check/environment and update unit tests | mutation test fails on missing/unknown M08 head; fresh and current upgrade reach `l2m08_0001` | P1/P6 |
| GAP-016 | P1 | M08 E2E directly instantiates domain objects | M08/E2E | no system completion proof | GAP-003–GAP-014 | Replace/augment with API→broker→workers→SQL/object store→M08→L5 journey; retain domain test as unit evidence | one synthetic MongoDB and one Drive PDF/DOCX/TXT run reaches final published receipt and browser projection | P7 |
| GAP-017 | P1 | no live configured infrastructure run in P0 | platform/operators | durability and provider behavior unverified | P1–P5 | Run isolated PostgreSQL+Redis+S3-compatible profile, then credential-gated Atlas/Drive and approved embedding model | run/artifact/receipt refs, restart/redelivery evidence, no skip counted PASS | P6/P7 |
| GAP-018 | P2 | runbooks still state M06-M08 absent; contract registry has stale “Future” labels | owning docs | operators can misread maturity | corresponding runtime gap closed | Update owner spec/plan/tasks/traceability and runbooks only after executable evidence | doc assertions are backed by callsite and consumer tests; historical evidence remains unchanged | each owner/P7 |

## Owner-specific governance deltas before code

- **M01:** update its plan/tasks for the new immutable full-pipeline policy, owner handler map, M08
  completion receipt and exact persistence authority. No new feature spec is required.
- **M06:** add runtime/configuration/outbox tasks to its existing plan/tasks/traceability; keep
  rule-only and model-mode evidence separate.
- **M07:** reopen tasks for typed SQL composition, real smoke and runtime registration; do not mark
  fake embeddings as live.
- **M08:** complete open T120/T121/T133–T136 and add durable API/outbox integration deltas.
- **L5-M01/M02:** add trusted-principal mount, durable readers, truthful command receipts and browser
  journey deltas to the existing plans/tasks.

## Backlog gate

P1 is actionable without guessing persistence authority. Known blockers remain open; no checklist
item above means a live provider, final publication, vector index, or checkpoint is already PASS.

