# Data Platform — Module-first baseline

This repository contains the executable foundation runtime plus module-local, incomplete Layer 1
implementations for L1-M01, L1-M02, and L1-M03. Layer 1 is **not globally activated** and must not
be treated as operational or complete. The reset baseline was subsequently extended without yet
wiring the Layer 1 modules into the main API/worker composition.

## Executable scope

Globally executable capabilities are limited to:

- foundation health, migration compatibility, audit and diagnostic smoke workflow;
- one PostgreSQL operational database and one Redis broker;
- one API process and one foundation worker;
- foundation migration head `f000_0001` through the main process role.

Layer 1 has contracts, domain/application code, SQLAlchemy mappings, isolated migrations,
module-local routers/workers, and a partial PostgreSQL metadata adapter. M01/M03 routers are not
mounted in the main API, their workers are not registered in the main worker, M03 production routes
still return stub data, and CP03 is DRAFT/NOT PASS. Contract maturity is mixed and recorded in
[integration/layer1/contract-registry.md](integration/layer1/contract-registry.md). See the
[P0 operational gap report](integration/layer1/layer1-operational-gap-report.md) for the executable
baseline and remaining gaps. No Layer 2 runtime or frontend is active.

## Repository shape

```text
src/data_platform/
├── foundation/        # executable platform foundation
├── shared/            # stable cross-module kernel/contracts/observability
├── layer1/            # module-local implementation; globally disabled/incomplete
└── bootstrap.py       # foundation-only composition root
```

Layer 1 module specs are indexed in [specs/README.md](specs/README.md). Migration and salvage
evidence is under [docs/migration](docs/migration).

## Local commands

Prerequisites are Python 3.12.11, uv 0.12.7 and Docker Compose.

```bash
uv sync --frozen
uv run python scripts/dev.py doctor
uv run python scripts/dev.py migration-check
uv run python scripts/dev.py quality
uv run python scripts/dev.py verify
uv run python scripts/dev.py up
uv run python scripts/dev.py down
```

`down` never removes volumes. The reset did not connect to, migrate, truncate or delete any
pre-existing database or Docker volume.

## Quality contract

The local gate verifies the frozen environment, formatting, lint, strict typing, architecture,
the executable contract registry, and non-integration tests. The architecture gate enforces:

- foundation/shared do not import layers;
- Layer 1 domain remains framework-free;
- cross-layer internals are forbidden;
- bootstrap remains foundation-only until the Layer 1 activation gate;
- Layer 1 contracts are versioned and ORM-free;
- superseded runtime terms and versioned routes do not re-enter active code/config.

See [docs/runbooks/local-development.md](docs/runbooks/local-development.md) and
[docs/architecture/boundaries.md](docs/architecture/boundaries.md).
