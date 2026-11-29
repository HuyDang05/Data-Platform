# Data Platform

A capability-gated data platform built as a modular monolith:

* **Layer 1** registers and discovers sources (MongoDB Atlas, Google Drive).
* **Layer 2** processes published assets through eight modules (M01-M08) into normalized records,
  resolved entities, semantic results, chunks/embeddings and an M08 quality-checked publication
  manifest.
* **Layer 3** materializes M08 manifests into serving stores (curated store, vector index, knowledge
  graph, metadata/lineage catalog).
* **Layer 4** serves retrieval (planner, structured/semantic/graph/lineage retrievers, evidence
  composer) behind one unified access API with policy enforcement.
* **Layer 5** is the Control Plane: a browser-safe management gateway (`/api/management/v1`) and the
  React console with 30 screens across sources & connectors, pipeline operations, processing
  outputs, quality & review, catalog / lineage / Layer 3 sync / knowledge query, monitoring, policy
  and audit. The console shows identifiers, versions and checksums only — never credentials, raw
  records, file content or vectors. Operator flow:
  [docs/runbooks/management-user-guide.md](docs/runbooks/management-user-guide.md); screen ↔ API
  mapping and known deviations: [docs/design/layer5/INTEGRATION.md](docs/design/layer5/INTEGRATION.md).

Start with [docs/architecture/system-overview.md](docs/architecture/system-overview.md) for the
end-to-end design and [docs/module-status.md](docs/module-status.md) for per-module status. The
machine-readable status is `GET /api/management/v1/layer2/capabilities`.

## Repository layout

```text
src/data_platform/
├── bootstrap.py       # composition root: api / worker / migrate / scheduler
├── foundation/        # configuration, health, migrations runner, audit, smoke diagnostics
├── shared/            # stable kernel, shared contracts, observability
├── layer1/            # source registry, connector adapters, validation/discovery
├── layer2/            # processing modules M01-M08 + publication/object store
├── layer3/            # curated_store, vector_index, knowledge_graph, metadata_lineage
├── layer4/            # retrieval_planner, *_retriever, context_evidence_composer,
│                      # access_policy, unified_access, wiring
└── layer5/management_gateway/   # browser-safe FastAPI gateway
frontend/management-web-app/     # React 19 + Ant Design console
migrations/            # Alembic chains (one alembic-*.ini per chain) + layer3 graph migrations
config/                # runtime policy files (Layer 4 access policy)
infra/compose.yml      # containerized foundation profile
scripts/               # developer/ops entry points (see below)
tests/                 # tests/<foundation|layerN>/<unit|contract|integration|security|e2e|...>
specs/                 # module specifications (speckit, design-time)
docs/                  # architecture, ADRs, runbooks, per-layer contract registries/checkpoints
```

## Local commands

Prerequisites: Python 3.12.11, uv 0.12.7, Node `^20.19 || ^22.13 || >=24`; Docker Compose only for
the containerized profile.

```bash
uv sync --frozen
uv run python scripts/dev.py doctor
uv run python scripts/dev.py migration-check
uv run python scripts/dev.py quality
uv run python scripts/dev.py verify
uv run python scripts/dev.py up      # Docker profile: PostgreSQL, Redis, API, worker
uv run python scripts/dev.py down    # never removes volumes
```

Full management runtime against the configured PostgreSQL (Supabase) and Redis (Redis Cloud):

```powershell
.venv\Scripts\python.exe scripts/dev_management.py
```

It migrates every chain, then starts the API (`http://127.0.0.1:8000`), a recovery scheduler, 8
queue-scoped `pool=solo` Celery workers and the Vite console (`http://127.0.0.1:5173`). See
[docs/runbooks/local-development.md](docs/runbooks/local-development.md) for worker groups, limits
and environment overrides, and
[docs/runbooks/management-user-guide.md](docs/runbooks/management-user-guide.md) for the operator
flow (Layer 1 publish → Layer 2 run to M04 → M05 cohort → M06 → M07 → M08).

Scripts:

| Script | Purpose |
| --- | --- |
| `scripts/dev.py` | doctor / quality / verify / Docker profile up-down |
| `scripts/dev_management.py` | full local runtime (migrate, API, workers, scheduler, console) |
| `scripts/check_architecture.py`, `scripts/verify_contracts.py` | quality gates |
| `scripts/m06_model_check.py`, `scripts/preflight_layer2_models.py` | model configuration checks |
| `scripts/reset_operational_data.py` | explicit operational data reset of Layers 1-3, the graph and `.runtime` (keeps models); see `docs/runbooks/fresh-run.md` |
| `scripts/offload_m04_batch_pages.py`, `scripts/backfill_l3m01_lookup_keys.py` | one-time data upgrades |
| `scripts/generate_wave1_contracts.py`, `scripts/l3_m02_contract_examples.py` | regenerate contract examples under `specs/` |
| `scripts/run_management_gateway_preview.py` | dependency-free gateway for the console E2E tests |
| `scripts/cleanup_locked_test_dirs.ps1` | remove leftover locked temp directories (run as Administrator) |

## Quality contract

The local gate verifies the frozen environment, formatting, lint, strict typing, architecture rules,
the executable contract registry and the full test suite with the branch-coverage threshold (85 %).
Architecture rules (`scripts/check_architecture.py`, `tests/architecture/test_boundaries.py`):

* foundation/shared do not import layers;
* layer domain packages are framework-free;
* cross-layer communication uses only versioned public contracts (Layer 2 imports only
  `data_platform.layer1.contracts.*`);
* a Layer 2 module reads another only through its `public` package;
* contracts are versioned and ORM-free.

See [docs/architecture/boundaries.md](docs/architecture/boundaries.md).

## Other profiles

* **Layer 2 Wave 4 production-like profile** — durability, reconciliation, retention and
  backup/restore drill: [docs/runbooks/layer2-wave4-production-like.md](docs/runbooks/layer2-wave4-production-like.md).
