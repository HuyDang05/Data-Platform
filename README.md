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

## Layer 1 discovery features

- F001 registers PostgreSQL sources and discovers relational metadata through `/api/v1`.
- F002 registers S3-compatible PDF collections and discovers technical metadata through
  `/api/v2`: path, size, checksum, validation status, safe PDF properties, provenance,
  versions, issues, and missing/reactivation lifecycle state. It deliberately does **not**
  extract PDF body text, create chunks or embeddings, or invoke an LLM.
- F003 discovers REST OpenAPI 3.1.1 operations and MCP 2025-11-25 capabilities through
  `/api/v3` as metadata-only catalog entries. It does **not** call REST business endpoints,
  read MCP resources, or invoke tools.

Run the pinned F002 acceptance path without a pre-existing local environment:

```bash
uv run --frozen python scripts/dev.py pdf-fixture --version v1
uv run --frozen python scripts/dev.py pdf-demo --profile integration
```

The first command verifies the synthetic fixture against its gold manifest. The second runs
the register -> access -> discover -> query -> lifecycle E2E scenarios. See the
[F002 acceptance guide](specs/003-discover-pdf-collection/quickstart.md) for focused and
regression commands.

Run the pinned F003 acceptance path without a pre-existing local environment:

```bash
uv run --frozen python scripts/dev.py f003-fixtures verify
uv run --frozen python scripts/dev.py f003-demo --flow rest
uv run --frozen python scripts/dev.py f003-demo --flow mcp
```

The first command checksums the synthetic REST and MCP gold fixtures. The demo commands run
the independent register -> test -> discover -> query E2E scenarios for each subflow. See the
[F003 acceptance guide](specs/004-discover-rest-mcp-capabilities/quickstart.md) for focused
failure, drift, and query commands.

- F004 indexes existing F002 document assets (PDF text, DOCX, Markdown/TXT) and retrieves
  **evidence-only** ContextPackages through `/api/v4`. It does **not** classify documents,
  invent summaries, run OCR, or enable embeddings in P1 (`LEXICAL_ONLY` with
  `SEMANTIC_INDEX_UNAVAILABLE`).

Run the pinned F004 acceptance path without registering a new source:

```bash
uv run --frozen python scripts/dev.py f004-fixtures verify --set p1
uv run --frozen python scripts/dev.py f004-demo --flow index
uv run --frozen python scripts/dev.py f004-demo --flow retrieve
uv run --frozen python scripts/dev.py f004-eval --gold p1
```

The fixture command checksums gold documents A–C and negatives. Index demo is F004A; retrieve
demo is F004B gold queries. Eval reports Hit@3 / Precision@8 on the labeled P1 set. See the
[F004 acceptance guide](specs/005-retrieve-documentation-context/quickstart.md).

- F005 classifies existing catalog assets through `/api/v5` into **proposal-only**
  AnnotationProposals (`PROPOSED` or `BLOCKED`). Four modes:
  `RULE_ONLY` → `RULE_GLOSSARY` → `RULE_GLOSSARY_CONTEXT` → `FULL` (optional structured LLM).
  It does **not** set `VERIFIED`, create ReviewTask, overwrite verified annotations, or publish
  to OpenMetadata.

Run the pinned F005 acceptance path against F001–F003 assets (no new source):

```bash
uv run --frozen python scripts/dev.py f005-fixtures verify --set p1
uv run --frozen python scripts/dev.py f005-demo --mode RULE_ONLY
uv run --frozen python scripts/dev.py f005-demo --mode RULE_GLOSSARY
uv run --frozen python scripts/dev.py f005-demo --mode RULE_GLOSSARY_CONTEXT
uv run --frozen python scripts/dev.py f005-demo --mode FULL --llm fake
uv run --frozen python scripts/dev.py f005-eval
```

The fixture command maps gold A–H onto existing catalog FQNs. Demos run independent E2E per
mode. Eval writes four-mode traces plus gold F/G/H routes to
`artifacts/f005/acceptance-report.md`. See the
[F005 acceptance guide](specs/006-semantic-metadata-classification/quickstart.md).

- F006 reviews F005 proposals through `/api/v6` into human decisions and
  **publish-eligibility**. It does **not** classify, retrieve context, overwrite
  AnnotationProposal rows, set verified metadata without a valid decision, or publish
  to OpenMetadata.

Run the pinned F006 HITL acceptance path against existing F005 proposals (no new source):

```bash
uv run --frozen python scripts/dev.py f006-fixtures verify --set p1
uv run --frozen python scripts/dev.py f006-demo --fixture A
uv run --frozen python scripts/dev.py f006-demo --fixture G
```

The fixture command checksums reviewers, policy, owners/retention, and gold A–G. Demo A
is APPROVE_WITH_EDITS; demo G is optimistic-lock conflict. Reports write to
`artifacts/f006/acceptance-report.md`. See the
[F006 acceptance guide](specs/007-hitl-review-enrichment/quickstart.md).

- F007 publishes verified catalog metadata through `/api/v7` into a **desired catalog
  projection**, fake OpenMetadata-compatible Table, **ProcessingPlan**, and
  `layer1.asset.published` handoff. It does **not** execute Layer 2, overwrite on ETag
  mismatch, or use a live OpenMetadata cluster by default.

Run the pinned F007 publication acceptance path against existing F006-verified assets:

```bash
uv run --frozen python scripts/dev.py f007-fixtures verify --set p1
uv run --frozen python scripts/dev.py f007-demo --fixture A
uv run --frozen python scripts/dev.py f007-demo --fixture F
uv run --frozen python scripts/dev.py f007-demo --fixture G
```

The fixture command checks mapping, publication policy, publishers, and gold A/B/F/G.
Demo A is SQL Table + READY plan; demo F is ETag CONFLICT; demo G is catalog 503 RETRYING.
Reports write to `artifacts/f007/acceptance-report.md`. See the
[F007 acceptance guide](specs/008-publish-catalog-handoff/quickstart.md).

- F008 consumes the public `layer1.asset.published` event into a Layer 2
  **ProcessingRun** (`QUEUED`) and an immutable workflow snapshot. It does **not**
  extract rows, query CRM, POST `/api/v1/layer2/runs`, or add Kafka. Status is
  `GET /api/v1/layer2/runs/{run_id}` with tenant concealment.

Run the pinned F008 intake acceptance path:

```bash
uv run --frozen python scripts/verify_contracts.py
uv run --frozen python scripts/dev.py f008-fixtures verify --set p1
uv run --frozen python scripts/dev.py f008-demo --fixture valid-sql-ready
uv run --frozen python scripts/dev.py f007-demo --fixture A
uv run --frozen python scripts/dev.py f008-demo --flow e2e-from-f007
```

The fixture command checks intake policy, readers (`layer2:run:read`), and the 22-item
P1 gold set. Demo `valid-sql-ready` queues one run; `e2e-from-f007` follows F007 Fixture A
through the outbox/Celery public boundary. Reports write to
`artifacts/f008/acceptance-report.md`. See the
[F008 acceptance guide](specs/009-layer2-intake-bootstrap/quickstart.md).

- F009 continues a F008 `QUEUED` run with a **controlled read-only** PostgreSQL
  extract of gold `public.customer`, deterministic normalization, quality/quarantine,
  and GET status plus quality-report. It does **not** assign ProcessingRun
  `SUCCEEDED`, extract into Layer 3, POST `/api/v1/layer2/runs`, or use Polars/Pandera/Kafka.

Run the pinned F009 structured-processing acceptance path:

```bash
uv run --frozen python scripts/verify_contracts.py
uv run --frozen python scripts/dev.py f009-fixtures verify --set p1
uv run --frozen python scripts/dev.py f009-demo --fixture valid-customer-batches
uv run --frozen python scripts/dev.py f007-demo --fixture A
uv run --frozen python scripts/dev.py f008-demo --flow e2e-from-f007
uv run --frozen python scripts/dev.py f009-demo --flow e2e-from-f007
```

The fixture command checks the extraction profile, quality policy, Layer 2 source
bindings, CRM `layer2_customer_reader` GRANT, and the 27-item P1 gold set. Demo
`valid-customer-batches` reads 10 rows in 4 keyset batches. `e2e-from-f007` is one
ProcessingRun from F007 publication through `READY_FOR_ENTITY_RESOLUTION`. Reports
write to `artifacts/f009/acceptance-report.md`. See the
[F009 acceptance guide](specs/010-postgresql-extraction-quality/quickstart.md).
