# KLTN Data Platform

F000 supplies the reproducible local foundation for the data platform: two isolated
PostgreSQL databases, Redis, a FastAPI health/smoke API, a Celery worker, migrations,
contract checks, and one shared quality gate.

## Prerequisites

- Git
- `uv` 0.12.7 (the project installs Python 3.12.11 through uv)
- Docker Engine with Docker Compose v2+ on Linux, or Docker Desktop with the WSL2 backend
- At least 4 CPU, 8 GiB Docker memory, 10 GiB free disk, and an available loopback API port

Start with the [local development runbook](docs/runbooks/local-development.md). It is the
single operational entry point and links to recovery guidance. Public HTTP behavior is
reviewed in [OpenAPI](specs/001-project-bootstrap/contracts/openapi.yaml); after bootstrap,
Swagger UI is available at `http://127.0.0.1:8000/docs`.

Pinned and tested dependencies are recorded in the [version matrix](docs/version-matrix.md).
The longer [F000 acceptance guide](specs/001-project-bootstrap/quickstart.md) remains the
source for complete acceptance scenarios and independent walkthrough evidence.
