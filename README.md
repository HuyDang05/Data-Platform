# Data Platform

A capability-gated data platform built as a modular monolith. Layer 1 registers and discovers
sources (MongoDB Atlas, Google Drive); Layer 2 processes the published assets through eight modules
(M01-M08) into normalized records, resolved entities, semantic results, chunks/embeddings and an
M08 quality-checked publication manifest; Layer 5 is the management gateway and React console.
Layers 3 (serving stores) and 4 (serving APIs) are not started yet.

Start with [docs/architecture/system-overview.md](docs/architecture/system-overview.md) for the
current end-to-end design, and [docs/module-status.md](docs/module-status.md) for the per-module
status. The machine-readable status is `GET /api/management/v1/layer2/capabilities`.

## Status (2026-11-20)

* **Layer 1** — M01 source registry, M02 connector adapters, M03 validation & discovery are
  implemented. MongoDB Atlas and Google Drive have exact adapter bindings and run in the development
  profile (Google Drive stays disabled by default outside development/test). The other connectors
  are BETA/view-only or catalog-only. CP03-v2 live acceptance is still NOT PASS
  (`LAYER1_PENDING_COMPLETION`).
* **Layer 2** — M01-M08 are implemented and run end to end in the development composition (policy
  `thesis-m01-m08-v1`, M06/M07/M08 behind manual gates). Real runs on the thesis dataset: MongoDB
  (10 collections, 57 360 records) → manifest COMPLETE; Google Drive (120 PDFs) → manifest PARTIAL
  with results waiting for human review. Production profiles and live acceptance are pending.
* **Layer 5** — management gateway (`/api/management/v1`) and React console
  (`frontend/management-web-app`) cover Layer 1 management and every Layer 2 module.

## Repository shape

```text
src/data_platform/
├── foundation/        # configuration, health, migrations, audit, smoke diagnostics
├── shared/            # stable kernel, contracts, observability
├── layer1/            # source registry, connector adapters, validation/discovery, management runtime
├── layer2/            # processing modules M01-M08 + shared publication/object store
│   ├── processing_workflow/        # M01 orchestrator
│   ├── database_api_mcp_ingestion/ # M02 record ingestion (MongoDB route)
│   ├── document_extraction/        # M03 PDF/DOCX/TXT extraction
│   ├── cleaning_normalization/     # M04
│   ├── entity_resolution/          # M05
│   ├── semantic_enrichment/        # M06
│   ├── chunking_embedding/         # M07
│   ├── quality_review/             # M08
│   ├── publication/                # shared object store, encryption, V3 publication port
│   ├── runtime_executors.py        # M01 step adapters for M02-M08
│   └── quality_inputs.py           # M08 input reader over the public readers
├── layer5/management_gateway/      # browser-safe FastAPI gateway
└── bootstrap.py       # composition root (api / worker / migrate / scheduler)
frontend/management-web-app/        # React 19 + Ant Design console
migrations/            # foundation, layer1 and layer2 Alembic chains
specs/                 # module specifications (design-time, see specs/README.md)
integration/           # contract registries, checkpoints, dated evidence
docs/                  # architecture, runbooks, status, ADRs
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

Useful scripts: `scripts/m06_model_check.py` (Gemini configuration check),
`scripts/preflight_layer2_models.py` (M07 dense model files), `scripts/reset_operational_data.py`
(explicit operational data reset), `scripts/verify_contracts.py` (contract registry).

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
* **Demo console** (`scripts/dev_local.py`, `scripts/demo_smoke.py`) — the earlier single-page demo
  that registers the operational PostgreSQL as a source and reads only `information_schema`
  metadata. It is kept for reference and is not the management application.
