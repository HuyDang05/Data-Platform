# Legacy inventory before the Architecture Reset

Recorded on 2026-10-10 from `main` at `c67139686c31ecc756b5b657e486cec4664ec830`.
The recoverable safety point is the local annotated tag
`pre-architecture-reset-c6713968`. Git history is the quarantine mechanism; no
`src/legacy` copy is permitted.

## Coverage and decision matrix

| File group | Before | Decision | Reset treatment |
| --- | ---: | --- | --- |
| `src/data_platform/foundation` | 40 files | ADAPT | Keep health, smoke, audit, migration, DB session, queue and security primitives; remove every Layer 1/2 queue, route, migration-head and credential coupling. |
| `src/data_platform/shared` | 15 files | KEEP | Keep stable kernel, public error/context/build/access contracts and redaction/logging utilities; architecture tests continue to prohibit layer imports. |
| `src/data_platform/layer1` | 195 files | REMOVE/REBUILD | Remove feature-first runtime. Recreate only the documented module-first package skeleton and DRAFT public-contract location. |
| `src/data_platform/layer2` | 77 files | QUARANTINE/REMOVE | Remove from active source, bootstrap, workers and migrations. Recovery is from the safety tag only. |
| `src/data_platform/bootstrap.py` | 1 file, about 900 lines | REBUILD | Foundation-only composition root; no Layer 1 or Layer 2 import or route/task registration. |
| `migrations/versions` | 1 foundation revision | KEEP | Retain `f000_0001_foundation.py`; verify a fresh upgrade when an ephemeral local database is available. |
| `migrations/layer1` | 7 business revisions | REMOVE/REBUILD | Record legacy schema here, then replace the active chain with an empty `layer1_integration` namespace and README. |
| `migrations/layer2` | 2 business revisions | QUARANTINE/REMOVE | Remove active namespace; history remains at the safety tag. |
| `specs` | 112 files / 10 feature specs | REMOVE/RESERVE | Replace with one README reserving exactly the three future Layer 1 module specs. |
| `tests` | 397 files | REBUILD | Preserve foundation/shared/security patterns, replace architecture rules, and remove regressions that encode the superseded F001-F009 contracts. |
| `infra/fixtures` | 88 legacy fixture files including provider/business payloads | REMOVE | No provider or business fixture belongs in the reset baseline. Future modules add versioned fixtures just in time. |
| `artifacts` and `tests/artifacts` | 23 tracked evidence/secret fixture files | REMOVE | Historical reports remain in Git; generated acceptance evidence is not baseline source. |
| `scripts` | 5 files | REBUILD/ADAPT | Rebuild the developer CLI, contract registry and AST boundary checker around the foundation baseline. |
| root/CI/Compose/docs/Spec-Kit | 58 visible/hidden files | ADAPT | Synchronize runtime, lock, image, workflows, runbooks, constitution and templates with module-first ownership. |
| `.agents/skills` | 18 project-local skill files | ADAPT selectively | Keep workflow skills; remove user-story-first instructions that contradict module-first task generation. |

The inventory covers all 1,013 files returned by `rg --files --hidden -g
!.git/**`. Files not enumerated individually above inherit their containing file-group
decision. The nine already-missing tracked `.pytest-tmp-*` secret fixtures are treated as
user-preserved deletions and are not restored.

## Executable surface before reset

- 329 runtime files: 40 foundation, 15 shared, 195 Layer 1, 77 Layer 2,
  package root and bootstrap.
- 58 HTTP route decorators: 3 foundation, 53 Layer 1 and 2 Layer 2.
- Worker/task graph included foundation smoke, Layer 1 operations/publication and Layer 2
  intake, dispatch and structured processing.
- Active schema graph included one foundation revision, seven Layer 1 revisions and two
  Layer 2 revisions.
- Active contracts included `/api/v1` through `/api/v7`, `ProcessingPlan`,
  `layer1.asset.published`, classification, review and catalog-publication surfaces.
- `pyproject.toml` carried provider/parser dependencies for S3, OpenAPI, MCP, PDF, DOCX and
  canonicalization that are not required by the foundation baseline.

## Legacy schema inventory

The removed `layer1_catalog` chain created source/configuration/scope, operation, asset,
metadata-version, document-index/retrieval, classification, review and catalog-publication
state. The removed `layer2_processing` chain created inbox/outbox, workflow/run/step,
checkpoint, normalized-data, quality and artifact-manifest state. Those schemas encode the
superseded handoff and must not be renamed into the new model.

No database was connected to, stamped, downgraded, dropped or reset. Docker was unavailable
at inventory time, while local Compose manifests showed prior development/test projects.
Therefore every pre-existing volume is classified as potentially preservable. Reset
verification may create only an isolated ephemeral project and must never target those names.

## Baseline evidence

- Frozen dependency check: PASS (90 packages, no changes).
- Ruff lint: PASS.
- Contract verifier: PASS for the old contract graph.
- Old architecture checker: PASS.
- Ruff format: FAIL on three line-ending-only working-tree files.
- Mypy: FAIL with 75 errors in 16 legacy feature files.
- Tests excluding E2E and coverage: 1,029 passed, 16 skipped, 94 deselected, 1 failed.
  The failure exposed a stale worker-queue assertion versus the actual Layer 2 queue.
- Docker/volume inspection: unavailable because the Docker daemon was not running; no
  mutation was attempted.

