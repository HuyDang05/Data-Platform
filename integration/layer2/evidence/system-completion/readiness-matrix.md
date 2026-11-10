# P0 capability and validation readiness matrix

Legend: **IMPLEMENTED** = code exists; **WIRED** = reachable from shared entrypoint; **CONFIGURED** =
required exact profiles/secrets/services supplied; **EXECUTED** = the intended environment ran;
**VERIFIED** = acceptance evidence passed. A later column never follows automatically from an
earlier one.

## Capability matrix at HEAD `d262fb3`

| Capability | Implemented | Wired | Configured | Executed | Verified | Current result |
| --- | --- | --- | --- | --- | --- | --- |
| M01-M05 local orchestration | yes | yes | development | targeted tests; historical local run | local only | AVAILABLE for M01-M05 scope |
| M06 rule-only semantics | yes | no | no shared registry/policy | direct tests only | deterministic local | **FAIL runtime** |
| M06 model semantics | adapter/domain yes | no | no approved endpoint/secret/profile/calibration | no | no | **BLOCKED_CONFIGURATION** |
| M07 deterministic chunking | yes | no | fake defaults only | direct tests only | deterministic local | **FAIL runtime** |
| M07 fake embedding | yes | no | test fake | tests | local fake | not real capability |
| M07 real embedding | callable adapters only | no | no loader/profile | placeholder smoke skipped | no | **BLOCKED_CONFIGURATION** |
| M08 quality rules | yes | no | no shared rule/runtime binding | direct tests only | deterministic local | **FAIL runtime** |
| M08 human review/effects | domain/application yes | no | in-memory test store | direct tests | local protocol | **FAIL durable path** |
| M08 final publication V3 | bridge/domain yes | no | no durable receipt source/real consumer | direct tests | local bridge only | **BLOCKED** |
| Trusted management V2 | router yes | no | no principal middleware/runtime state | isolated TestClient | test-only | **FAIL application mount** |
| Layer 5 M06-M08 UI | metadata placeholders | M01-M05 UI only | n/a | frontend build | compile only | **FAIL journey** |
| Layer 3 handoff | reference seam yes | intermediate M01-M05 | no real consumer | local tests | candidate | not serving/index ready |
| Vector search | no Layer 2 owner by design | no | no | no | no | explicitly out of Layer 2 scope |

## Validation ladder

| Level | Required environment | What must be proven | P0 status |
| --- | --- | --- | --- |
| A — local deterministic | in-memory/fake adapters, frozen synthetic fixtures | contracts, domain invariants, exact owner boundaries, no payload leaks | PASS for focused M06-M08 tests; mypy FAIL |
| B — real infrastructure | isolated PostgreSQL, Redis/Celery, S3-compatible encrypted store | migrations, CAS, inbox/outbox, restart, redelivery, encrypted receipt, durable readers | BLOCKED/not run for M06-M08 |
| C — live provider/model | test Atlas, Drive, approved pinned tokenizer/model/profile; no paid call without configured budget | immutable provider bindings, PDF/DOCX/TXT and records, real vector integrity, bounded model usage | BLOCKED_CONFIGURATION |
| D — full browser journey | application API/worker/scheduler + L5 + browser | explicit process action through ACCEPTED→COMMITTED→PUBLISHED, review/effect polling, safe final projection | FAIL; executable path stops at M05 |

## Finite demo scope

The completion demo is intentionally limited to:

1. one isolated tenant and synthetic data only;
2. MongoDB records plus Google Drive PDF with text layer, DOCX and TXT;
3. M06 `RULE_ONLY` first, with no model dependency;
4. deterministic M07 chunking plus `TEST_FAKE` only for plumbing, clearly labelled;
5. an approved pinned real embedding profile as a separate later gate;
6. generator and critic configured independently—critic must never silently reuse generator config;
7. M08 human review, owner-effect reconciliation, immutable accepted manifest and final publication
   receipt;
8. Layer 5 browser display of distinct `ACCEPTED`, owner `COMMITTED`, final `PUBLISHED`, and serving
   eligibility states.

Explicit exclusions: OCR acceptance, production business data, unbudgeted paid model calls,
thesis-scale load/soak before P7, and vector search. A valid Layer 3 bridge receipt does not mean an
index exists or retrieval is ready.

## Configuration contract required by later prompts

Names below are proposed owner-scoped keys to add through typed settings; they do not exist yet and
must not be treated as configured:

| Owner | Required references (values must be file/ref based where secret) |
| --- | --- |
| M06 | execution mode; semantic policy/profile root; optional model endpoint allowlist, secret-ref file, model/tokenizer/prompt digests, calibration receipt, call/token/cost ceilings |
| M07 | chunk policy root; tokenizer profile reference/digest; embedding profile reference, execution kind, model/runtime digest, dimension/batch/deadline; optional secret-ref file |
| M08 | quality rule bundle root; separate critic profile and optional secret ref; separate generator profile and optional secret ref; reviewer lease policy; publication/retention profile roots |
| shared infrastructure | existing PostgreSQL identity/password file, broker configuration/password file, S3-compatible endpoint/bucket/region/access key/secret-key file, encryption master-key file/version |

Exact environment key names must be introduced by the owning typed settings change in P2–P4 and
documented in `.env.example` without values. P0 does not invent a secret or read any credential.

## Promotion conditions

- **M06 AVAILABLE:** rule-only shared worker and durable reader pass Level B; model mode remains a
  separate capability until Level C.
- **M07 AVAILABLE:** deterministic chunking and chosen profile are shared-runtime wired; fake is
  never sufficient for real-embedding availability.
- **M08 AVAILABLE:** SQL review/effect/manifest state, durable outbox and truthful API receipts pass
  Level B.
- **Final PUBLISHED:** exact M08 manifest plus V3 durable receipt set is verified; an intermediate
  M01-M07 completion is only `COMMITTED`/waiting.
- **Serving/index ready:** requires a real downstream consumer acknowledgement. It is not inferred
  from Layer 3 handoff validity or M07 vector artifacts.

## P7 validation snapshot (2026-11-08, working tree on HEAD `8c19bc6`)

This section is the current P7 result; the P0 matrix above remains historical evidence. P7 did not
rewrite earlier outcomes or infer live readiness from deterministic tests.

| Capability/gate | Implemented | Wired | Configured | Executed | Verified | P7 result |
| --- | --- | --- | --- | --- | --- | --- |
| deterministic M06-M08 contracts/domain | yes | owner/public ports | local fixtures | focused + whole repo | functional tests pass | **LOCAL VERIFIED** |
| trusted review/publication API and UI | yes | API routes/frontend routes | development authority available in code | API/component suites | automated only | **LOCAL VERIFIED; BROWSER BLOCKED** |
| M06 real model | yes | runtime seam exists | no profile | preflight only | no provider call | **BLOCKED_CONFIGURATION** |
| M07 real embedding | yes | runtime seam exists | no profile | preflight only | no provider call | **BLOCKED_CONFIGURATION** |
| M06/M07/M08 workers | handlers/seams partial | queue routes exist; concrete deployable registration incomplete | no | no live workflow | no | **NOT READY** |
| isolated PostgreSQL concurrency | harness exists | guarded URL | `L2_P1_POSTGRES_TEST_URL` absent | skipped | no | **BLOCKED_INFRASTRUCTURE** |
| broker restart/fault injection | recovery logic/tests exist | shared runtime partial | Docker daemon unavailable | no | no | **BLOCKED_INFRASTRUCTURE** |
| encrypted object storage | local encrypted bridge exists | final-publication adapter | no isolated S3-compatible service in Compose | local bridge only | deterministic receipt checks | **LOCAL ONLY** |
| frontend static/component gates | yes | yes | local toolchain | typecheck/lint/test/a11y/build | pass | **VERIFIED AUTOMATED** |
| browser journey | code/routes exist | yes | no browser surface | no | no | **BLOCKED_ENVIRONMENT** |
| full repository tests | yes | n/a | local Python 3.12.11 | 1011 pass, 6 skip | functional pass | **PASS FUNCTIONAL** |
| repository coverage gate | n/a | n/a | threshold 85% | 78.46% | no | **FAIL** |

P7 verdict: **NOT_READY**. The deterministic demo components are usable with explicit limits, but
the release gate cannot be promoted while coverage is below 85%, concrete M06-M08 workers are not
registered/configured, and the isolated durability/browser/live-model gates have not executed.

## Final local-business snapshot (2026-11-09)

This additive section does not rewrite P0-P7. It evaluates only the explicitly scoped durable
local-development profile.

| Local business gate | Result | Evidence |
| --- | --- | --- |
| one-command startup | PASS | `scripts/dev_management.py --profile local-business` |
| M06/M07/M08 composition | PASS | public step command/status trace persisted in SQLite |
| truthful capability | PASS | configured and worker-ready; LOCAL_DETERMINISTIC |
| automatic/document/review journeys | PASS | synthetic IDs in `FINAL-LOCAL-BUSINESS.md` |
| negative no-publish | PASS | failed run has no manifest/head |
| restart/idempotency | PASS | process restart readback and stable keys |
| UI projections | PASS AUTOMATED | typecheck/lint/53 component tests/build |
| browser walkthrough | BROWSER_MANUAL_PENDING | runbook supplied; non-blocking for local profile |
| production/live/load/security/coverage/L3 | DEFERRED | outside this local-business gate |

Local verdict: **LOCAL_BUSINESS_WORKFLOW_READY**. Production release remains governed by the
unchanged P7 and later production-hardening gates.

## Final local-business snapshot (2026-11-09)

This additive section does not rewrite P0-P7. It evaluates only the explicitly scoped durable
local-development profile.

| Local business gate | Result | Evidence |
| --- | --- | --- |
| one-command startup | PASS | `scripts/dev_management.py --profile local-business` |
| M06/M07/M08 composition | PASS | public step command/status trace persisted in SQLite |
| truthful capability | PASS | configured and worker-ready; LOCAL_DETERMINISTIC |
| automatic/document/review journeys | PASS | synthetic IDs in `FINAL-LOCAL-BUSINESS.md` |
| negative no-publish | PASS | failed run has no manifest/head |
| restart/idempotency | PASS | process restart readback and stable keys |
| UI projections | PASS AUTOMATED | typecheck/lint/53 component tests/build |
| browser walkthrough | BROWSER_MANUAL_PENDING | runbook supplied; non-blocking for local profile |
| production/live/load/security/coverage/L3 | DEFERRED | outside this local-business gate |

Local verdict: **LOCAL_BUSINESS_WORKFLOW_READY**. Production release remains governed by the
unchanged P7 and later production-hardening gates.

## P7 validation snapshot (2026-11-08, working tree on HEAD `8c19bc6`)

This section is the current P7 result; the P0 matrix above remains historical evidence. P7 did not
rewrite earlier outcomes or infer live readiness from deterministic tests.

| Capability/gate | Implemented | Wired | Configured | Executed | Verified | P7 result |
| --- | --- | --- | --- | --- | --- | --- |
| deterministic M06-M08 contracts/domain | yes | owner/public ports | local fixtures | focused + whole repo | functional tests pass | **LOCAL VERIFIED** |
| trusted review/publication API and UI | yes | API routes/frontend routes | development authority available in code | API/component suites | automated only | **LOCAL VERIFIED; BROWSER BLOCKED** |
| M06 real model | yes | runtime seam exists | no profile | preflight only | no provider call | **BLOCKED_CONFIGURATION** |
| M07 real embedding | yes | runtime seam exists | no profile | preflight only | no provider call | **BLOCKED_CONFIGURATION** |
| M06/M07/M08 workers | handlers/seams partial | queue routes exist; concrete deployable registration incomplete | no | no live workflow | no | **NOT READY** |
| isolated PostgreSQL concurrency | harness exists | guarded URL | `L2_P1_POSTGRES_TEST_URL` absent | skipped | no | **BLOCKED_INFRASTRUCTURE** |
| broker restart/fault injection | recovery logic/tests exist | shared runtime partial | Docker daemon unavailable | no | no | **BLOCKED_INFRASTRUCTURE** |
| encrypted object storage | local encrypted bridge exists | final-publication adapter | no isolated S3-compatible service in Compose | local bridge only | deterministic receipt checks | **LOCAL ONLY** |
| frontend static/component gates | yes | yes | local toolchain | typecheck/lint/test/a11y/build | pass | **VERIFIED AUTOMATED** |
| browser journey | code/routes exist | yes | no browser surface | no | no | **BLOCKED_ENVIRONMENT** |
| full repository tests | yes | n/a | local Python 3.12.11 | 1011 pass, 6 skip | functional pass | **PASS FUNCTIONAL** |
| repository coverage gate | n/a | n/a | threshold 85% | 78.46% | no | **FAIL** |

P7 verdict: **NOT_READY**. The deterministic demo components are usable with explicit limits, but
the release gate cannot be promoted while coverage is below 85%, concrete M06-M08 workers are not
registered/configured, and the isolated durability/browser/live-model gates have not executed.

