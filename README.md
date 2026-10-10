# Data Platform — Architecture Reset Baseline

This repository now contains the foundation runtime and a deliberately empty Layer 1 skeleton.
The reset replaces the previous feature-sequence architecture with a module-first,
contract-first modular monolith. Layer 1 business behavior is **NOT_IMPLEMENTED**.

## Executable scope

Only these capabilities are executable:

- foundation health, migration compatibility, audit and diagnostic smoke workflow;
- one PostgreSQL operational database and one Redis broker;
- one API process and one foundation worker;
- foundation migration head `f000_0001`.

Layer 1 currently contains boundary documentation and package markers only. Its six proposed
contracts remain DRAFT in [integration/layer1/contract-registry.md](integration/layer1/contract-registry.md).
No Layer 2 runtime, frontend, source connector or business workflow is active.

## Repository shape

```text
src/data_platform/
├── foundation/        # executable platform foundation
├── shared/            # stable cross-module kernel/contracts/observability
├── layer1/            # NOT_IMPLEMENTED module-first skeleton
└── bootstrap.py       # foundation-only composition root
```

Reserved Layer 1 module specs are listed in [specs/README.md](specs/README.md). Migration and
salvage evidence is under [docs/migration](docs/migration).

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
- bootstrap remains foundation-only;
- Layer 1 contracts are versioned and ORM-free;
- superseded runtime terms and versioned routes do not re-enter active code/config.

See [docs/runbooks/local-development.md](docs/runbooks/local-development.md) and
[docs/architecture/boundaries.md](docs/architecture/boundaries.md).
