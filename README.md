<div align="center">

# Data Platform

**A contract-first, layered data platform that turns heterogeneous enterprise sources — NoSQL
records and unstructured documents — into governed, quality-checked and queryable knowledge.**

![Python](https://img.shields.io/badge/Python-3.12.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688?logo=fastapi&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-5.6-37814A?logo=celery&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17%20%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7.4-DC382D?logo=redis&logoColor=white)
![Neo4j](https://img.shields.io/badge/Neo4j-AuraDB-4581C3?logo=neo4j&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)

*Undergraduate thesis project (Khóa luận tốt nghiệp)*

[Overview](#1-overview) ·
[Architecture](#2-system-architecture) ·
[Installation](#5-installation-and-configuration) ·
[Running](#6-running-the-system) ·
[Demo](#7-demonstration-walkthrough) ·
[Testing](#8-testing-and-quality-gates) ·
[Limitations](#11-known-limitations)

</div>

---

## Table of contents

1. [Overview](#1-overview)
2. [System architecture](#2-system-architecture)
3. [Technology stack](#3-technology-stack)
4. [Repository structure](#4-repository-structure)
5. [Installation and configuration](#5-installation-and-configuration)
6. [Running the system](#6-running-the-system)
7. [Demonstration walkthrough](#7-demonstration-walkthrough)
8. [Testing and quality gates](#8-testing-and-quality-gates)
9. [Configuration reference](#9-configuration-reference)
10. [Troubleshooting](#10-troubleshooting)
11. [Known limitations](#11-known-limitations)
12. [Further documentation](#12-further-documentation)
13. [Author and license](#13-author-and-license)

---

## 1. Overview

Organizations keep operational data in very different shapes: transactional records in document
databases, policies and case files as PDFs in shared drives. Answering a simple business question —
*"what do we know about customer X, their orders, their complaints, and which policy applies?"* —
requires reading both, reconciling identities across them, judging data quality and controlling who
may see what.

**Data Platform** is an end-to-end system that addresses this problem. It is organized into five
layers, each owning one responsibility and communicating with the others only through versioned,
machine-verified contracts:

| Layer | Name | What it does |
| --- | --- | --- |
| **L1** | Integration & Connectors | Registers sources (MongoDB Atlas, Google Drive), stores credentials encrypted, validates connectivity, discovers metadata and publishes an approved *source manifest*. |
| **L2** | Processing | Eight modules (M01–M08): workflow orchestration, ingestion, document extraction, normalization, cross-source entity resolution, semantic extraction (rules + optional LLM), chunking and embedding, and a quality gate that publishes an immutable *publication manifest*. |
| **L3** | Storage | Pulls each published manifest into four serving stores: a curated relational store, a vector index, a knowledge graph and a metadata / evidence / lineage catalog. |
| **L4** | Knowledge Access | A governed retrieval API: question understanding, retrieval planning, structured / lexical / dense / graph / lineage retrievers, evidence composition and a policy engine with PII masking. |
| **L5** | Management (Control Plane) | A browser-safe management gateway and a React console (sign-in page and 31 screens) that operates the whole pipeline; each role sees only the screens and commands the administrator granted. |

### Key characteristics

* **Contract-first, modular monolith.** One deployable unit, but strict module boundaries enforced by
  architecture tests: layers exchange only versioned public contracts, and a Layer 2 module reads
  another only through its `public` package.
* **Cross-source entity resolution.** Customer, order and ticket codes found in PDF documents are
  linked deterministically to the corresponding MongoDB entities; uncertain matches go to a human
  review queue.
* **Explainable semantics.** Deterministic rules run first; when a Gemini model is configured it is
  consulted only for documents the rules cannot settle, and every model answer must quote text that
  actually exists on the cited line.
* **Quality gate before publication.** 18 deterministic rules per unit; results that need a person
  are routed to review; only exact, checksum-bound owner references are published.
* **Governed retrieval.** Every Layer 4 answer carries a policy decision, the snapshot it was bound
  to, evidence and citations; personal data is masked according to the access policy.
* **Role-based console.** Internal accounts sign in (there is no self-registration); the platform
  administrator grants screens and commands per role, the console locks the rest and the gateway
  refuses commands a role was not granted.
* **Safe by construction.** The browser never receives credentials, raw records, file content or
  vectors — only identifiers, versions, checksums and safe error codes. Secrets are read from files
  and never placed in URLs, logs or `.env`.

### Thesis dataset

The system was exercised end to end on a Vietnamese e-commerce customer-care dataset:

| Source | Content |
| --- | --- |
| MongoDB Atlas | 10 collections, ~57 000 records: `carts`, `channel_customers`, `order_events`, `orders`, `payments`, `product_listings`, `promotions`, `return_requests`, `shipments`, `tickets` |
| Google Drive | 120 PDF documents (policies, case notes and correspondence that mention customer, order and ticket codes) |

The dataset itself is hosted in the author's MongoDB Atlas cluster and Google Drive folder and is
**not** distributed with this repository. To reproduce the demonstration you need read access to an
equivalent database and folder (see [§5.6](#56-prepare-the-data-sources)).

---

## 2. System architecture

### 2.1 Layered view

```mermaid
flowchart LR
    subgraph SRC[External sources]
        MDB[(MongoDB Atlas)]
        GD[(Google Drive)]
    end

    subgraph L1[Layer 1 · Integration]
        REG[Source registry<br/>+ credential vault]
        VD[Validation &<br/>discovery]
        PUB[Candidate review<br/>& source manifest]
    end

    subgraph L2[Layer 2 · Processing]
        M01[M01 Workflow]
        M02[M02 Ingestion]
        M03[M03 Extraction]
        M04[M04 Normalization]
        M05[M05 Entity resolution]
        M06[M06 Semantics]
        M07[M07 Chunking & embedding]
        M08[M08 Quality & publication]
    end

    subgraph L3[Layer 3 · Storage]
        C1[(Curated store)]
        C2[(Vector index)]
        C3[(Knowledge graph)]
        C4[(Catalog & lineage)]
    end

    subgraph L4[Layer 4 · Knowledge access]
        Q[Planner · retrievers ·<br/>evidence · policy]
    end

    subgraph L5[Layer 5 · Control Plane]
        GW[Management gateway<br/>/api/management/v1]
        UI[React console]
    end

    MDB --> REG
    GD --> REG
    REG --> VD --> PUB --> M01
    M01 --> M02 & M03
    M02 --> M04
    M03 --> M04
    M04 --> M05 --> M06 --> M07 --> M08
    M08 -- manifest (pull) --> C4
    C4 --> C1 & C2 & C3
    C1 & C2 & C3 & C4 --> Q
    UI --> GW
    GW -.operates.-> L1 & L2 & L3
    GW -.bridge.-> Q
```

### 2.2 End-to-end data flow

```text
Layer 1                                  Layer 2
source → validate → discover →           M01 manifest intake → immutable workflow snapshot
candidate review → publish manifest ──▶   ├─ records:   M02 → M04 → M05 → M06 ──────────────┐
                                          └─ documents: M03 → M04 → M05 → M06 → M07 ────────┤
                                                                                            ▼
                                               M08 quality gate → report + publication manifest
                                                     ▼  (Layer 3 pulls by manifest)
                                  L3-M04 catalog → L3-M01 curated · L3-M02 vector · L3-M03 graph
                                                     ▼
                                       Layer 4 governed query → evidence + citations
```

| Stage | Records (MongoDB) | Documents (Google Drive) |
| --- | --- | --- |
| **Read** | M02 reads each collection in pages of ≤ 500 records into encrypted, checksum-bound raw envelopes. | M03 verifies size/MD5/SHA-256, parses PDF/DOCX/TXT in an isolated subprocess with time and size limits and seals a document version with ordered elements and citations. |
| **Normalize** (M04) | Checksum-pinned commerce mapping: every field gets a state (`VALID`, `MISSING`, `INVALID`, `REDACTED`, …) and a normalized value; nothing is imputed. | Text normalization, reading order, roles and heading path; citations back to the raw file are kept. |
| **Resolve** (M05) | Canonical `CUSTOMER`, `ORDER`, `TICKET_COMPLAINT` entities and typed relations. | `DOCUMENT_MENTION` entities linked deterministically to the MongoDB entities (cross-source linkage). |
| **Enrich** (M06) | Relation counts, derived values and SLA assessments. | Document type, topics, claims, policy references and summary (rules first, optional Gemini assist). |
| **Index** (M07) | Not applicable (records are queried, not embedded). | Chunks with a code-point citation map; lexical BM25 profile and dense `BAAI/bge-m3` profile. |
| **Publish** (M08) | 18 rules per unit, review routing, immutable manifest of exact owner references (`COMPLETE` or `PARTIAL`). | Same. |

### 2.3 Runtime topology

The runtime is a **modular monolith**: a single code base composed in
[`src/data_platform/bootstrap.py`](src/data_platform/bootstrap.py) (the only composition root), started
in several process roles.

| Process | Role | Notes |
| --- | --- | --- |
| API | FastAPI + Uvicorn on `127.0.0.1:8000` | Management gateway, Layer 4 REST, health, OpenAPI at `/docs` |
| Workers | Celery (Redis broker), 14 queue-scoped processes by default | `pool=solo` on Windows; M05 is deliberately a single worker |
| Scheduler | Celery beat | Recovery, Layer 3 synchronization and source-reference resolution |
| Console | Vite dev server on `127.0.0.1:5173` | Proxies `/api/management` and `/health` to the API; sign-in required in `accounts` mode |

| Data | Location |
| --- | --- |
| Source registry, runs, candidates, manifests, Layer 2 metadata, M06/M07 results | PostgreSQL (schemas `layer1_integration`, `layer2_processing`) |
| Layer 2 content (raw envelopes, extracted documents, normalized values) | Encrypted object store — local disk under `.runtime/layer2` in development |
| Layer 3 serving stores | PostgreSQL schemas `layer3_curated`, `layer3_vector` (pgvector), `layer3_catalog`; Neo4j for the graph |
| Commands and task state | Redis |

A complete description of the current design is in
[docs/architecture/system-overview.md](docs/architecture/system-overview.md).

---

## 3. Technology stack

| Area | Technologies |
| --- | --- |
| Language and tooling | Python 3.12.11, [uv](https://docs.astral.sh/uv/) 0.12.7, Ruff, mypy (strict), pytest |
| API and messaging | FastAPI, Uvicorn, Pydantic v2, Celery 5 on Redis |
| Persistence | PostgreSQL 17 + pgvector, SQLAlchemy 2, Alembic, psycopg 3; Neo4j (driver 6) |
| Connectors | PyMongo (MongoDB Atlas), Google API client (Drive, service account) |
| Document processing | pypdf, python-docx, phonenumbers |
| Embeddings | `BAAI/bge-m3` (pinned revision, verified by SHA-256) via sentence-transformers on CPU PyTorch |
| Language model (optional) | Google Gemini for M06 document reading, with quota pacing and an answer cache |
| Security | `cryptography` (encrypted credential vault and content store), file-based secrets |
| Frontend | React 19, TypeScript 5.9, Vite 7, Ant Design 6, TanStack Query, React Router 7, Zod, Recharts |
| Frontend testing | Vitest, Testing Library, axe-core |

Exact pins are in [`pyproject.toml`](pyproject.toml) / [`uv.lock`](uv.lock) and
[`src/frontend/management-web-app/package.json`](src/frontend/management-web-app/package.json); a summary is in
[docs/version-matrix.md](docs/version-matrix.md).

---

## 4. Repository structure

The layers are the spine of the system and their folders read in pipeline order. Inside a layer,
`mNN_*` is processing module N (the same number as in the console, the specifications and the tests);
`wiring/` holds the code that connects modules, and `contracts/` the versioned public contracts.

All program code lives under `src/`: the Python backend, the React console, the database
migrations, the operations scripts and the Layer 4 access policy. The cited papers are in
`references/` (see [references/README.md](references/README.md)).

```text
.
├── src/                              # ALL PROGRAM CODE
├── src/data_platform/                #   Python backend (Layers 1–5)
│   ├── bootstrap.py                  # composition root: api | worker | scheduler | migrate …
│   ├── bootstrap_layer2.py           #   Layer 2 part of the composition root
│   ├── layer1_integration/           # SOURCES
│   │   ├── m01_source_registry/
│   │   ├── m02_connector_adapters/
│   │   └── m03_validation_discovery/ #   publishes the source manifest
│   ├── layer2_processing/            # PROCESSING (M01 orchestrates M02 → M08)
│   │   ├── m01_processing_workflow/
│   │   ├── m02_ingestion/            #   records
│   │   ├── m03_document_extraction/  #   documents
│   │   ├── m04_cleaning_normalization/
│   │   ├── m05_entity_resolution/
│   │   ├── m06_semantic_enrichment/
│   │   ├── m07_chunking_embedding/
│   │   ├── m08_quality_review/       #   quality gate → publication manifest
│   │   ├── artifact_store/           #   encrypted content store
│   │   └── wiring/                   #   step executors, worker registry
│   ├── layer3_storage/               # SERVING STORES
│   │   ├── m01_curated_store/  m02_vector_index/  m03_knowledge_graph/
│   │   └── m04_metadata_lineage/     #   pulls manifests, coordinates the other three
│   ├── layer4_access/                # GOVERNED RETRIEVAL
│   │   ├── m01_unified_access/       #   the only entry point
│   │   ├── m02_retrieval_planner/    m03…m06 retrievers
│   │   ├── m07_context_evidence_composer/  m08_access_policy/
│   │   └── wiring/
│   ├── layer5_management/            # CONTROL PLANE (backend)
│   │   └── m01_management_gateway/   #   access/ api/ pipeline/ sources/ catalog/ knowledge/ governance/ …
│   ├── foundation/                   # configuration, health, migrations, audit, app factory
│   └── shared/                       # stable kernel, shared contracts, observability
├── src/frontend/management-web-app/  # CONTROL PLANE (React): src/modules/<menu group>/<screen>/
├── src/migrations/                   # Alembic chains and Neo4j graph migrations
├── src/scripts/                      # developer and operations entry points (see §6.3)
├── src/config/layer4/                # Layer 4 access policy
├── references/                       # cited papers (PDF) and their index
├── specs/<layer>-<module>-<name>/    # as-built specification (Vietnamese) and contracts per module
├── tests/<layer>/<module>/<kind>/    # same tree as the source; common/ spans several modules
├── docs/                             # architecture, runbooks, UI design, version matrix, ADRs
├── .env.example                      # documented configuration template (no secrets)
└── pyproject.toml / uv.lock          # Python project and locked dependencies
```

### Naming conventions

| Item | Convention | Example |
| --- | --- | --- |
| Layer package | `layerN_<role>` | `layer2_processing` |
| Module package | `mNN_<name>` | `m05_entity_resolution` |
| Inside a module | `domain/`, `application/`, `ports/`, `infrastructure/`, `public/` | |
| Specification folder | `lN-mNN-<name>` | `specs/l2-m05-entity-resolution` |
| Test folder | `tests/<layer>/<module>/<kind>` | `tests/layer2_processing/m05_entity_resolution/unit` |
| Screen folder | `modules/<group>/<screen>/` | `modules/processing/stages/` |
| Screen files | `XxxPage.tsx`, `<screen>.model.ts`, `<screen>.css` | `StagesPage.tsx`, `stages.model.ts` |

Database schema names, Alembic revisions, Celery task and queue names, error codes and environment
variables keep their original identifiers (`layer2_processing`, `layer2.m05.…`, `DATA_PLATFORM_…`).

---

## 5. Installation and configuration

The reference environment of the thesis is **Windows 11** with managed cloud services (Supabase
PostgreSQL, Redis Cloud, Neo4j AuraDB). All commands below are run from the repository root. Commands
are shown for PowerShell; the `uv run …` commands are identical on Linux and macOS.

### 5.1 Prerequisites

**Software**

| Tool | Version | Purpose |
| --- | --- | --- |
| Git | any recent | clone the repository |
| uv | **0.12.7** (enforced by `pyproject.toml`) | Python toolchain; installs Python 3.12.11 itself |
| Node.js | `^20.19`, `^22.13` or `>=24` (Node 23 is not supported) | Control Plane console |

**External services**

| Service | Required for | Reference setup |
| --- | --- | --- |
| PostgreSQL 17 with the `vector` extension | all layers | Supabase (session pooler, port 5432) |
| Redis 7 | task broker | Redis Cloud (TLS, 256-connection plan) |
| Neo4j 5 | L3-M03 knowledge graph | Neo4j AuraDB |
| MongoDB Atlas | record source | read-only database user, IP allow-listed |
| Google Cloud service account | document source | Drive API enabled, folder shared as *Viewer* |
| Google Gemini API key | *optional* M06 model assist | without it M06 runs rules only |

**Hardware.** 16 GB RAM is recommended (each solo worker is a full Python process of ~230 MB and the
dense embedding model is loaded by the M07 worker), plus ~5 GB of free disk for the virtual
environment, the 2.2 GB embedding model and the local content store.

### 5.2 Clone and install dependencies

```powershell
git clone <repository-url> "Data Platform"
cd "Data Platform"

# Backend: installs Python 3.12.11 if needed and the locked dependencies
# (default groups: dev + embedding, CPU-only PyTorch)
uv sync --frozen

# Frontend
cd src/frontend/management-web-app
npm ci
cd ../..
```

> To build a lighter environment without dense embeddings, use `uv sync --frozen --no-group embedding`;
> M07 then runs with the lexical (BM25) profile only.

### 5.3 Create the environment file

```powershell
Copy-Item .env.example .env
```

`.env` holds **only non-secret settings and file paths**. Every password, key and token lives in a
separate file under `DATA_PLATFORM_SECRET_ROOT` (default `.secrets/data-platform-foundation-dev/`),
which is ignored by Git. Edit `.env` as follows.

**a) Core platform**

```dotenv
DATA_PLATFORM_PROFILE=development
DATA_PLATFORM_TENANT_ID=thesis-org          # organization used by the console, Layer 3 and Layer 4
DATA_PLATFORM_BIND_HOST=127.0.0.1           # keep loopback: development identity headers are trusted
DATA_PLATFORM_API_PORT=8000
DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME=true
DATA_PLATFORM_ENABLE_LAYER2_RUNTIME=true
DATA_PLATFORM_LAYER2_CONTENT_ROOT=.runtime/layer2
```

**b) PostgreSQL** — for Supabase use the *session pooler* host and port 5432. The launcher
automatically routes runtime processes to the transaction pooler (port 6543) and keeps migrations on
the session pooler.

```dotenv
DATA_PLATFORM_OPERATIONAL_IDENTITY__HOST=aws-0-<region>.pooler.supabase.com
DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT=5432
DATA_PLATFORM_OPERATIONAL_IDENTITY__DATABASE=postgres
DATA_PLATFORM_OPERATIONAL_USER=postgres.<project-ref>
DATA_PLATFORM_DATABASE_POOL_MODE=session
DATA_PLATFORM_OPERATIONAL_PASSWORD_FILE=.secrets/data-platform-foundation-dev/operational-password
```

**c) Redis** — either a local, credential-free broker (`DATA_PLATFORM_BROKER_URL=redis://127.0.0.1:6379/0`)
or a managed broker described by all six fields below (they take precedence over `BROKER_URL`):

```dotenv
DATA_PLATFORM_BROKER_HOST=<redis-host>
DATA_PLATFORM_BROKER_PORT=<redis-port>
DATA_PLATFORM_BROKER_DATABASE=0
DATA_PLATFORM_BROKER_USER=default
DATA_PLATFORM_BROKER_PASSWORD_FILE=.secrets/data-platform-foundation-dev/redis-password
DATA_PLATFORM_BROKER_TLS=true
```

**d) Layer 3 serving stores** (opt-in; all four are needed for the full demonstration):

```dotenv
DATA_PLATFORM_ENABLE_LAYER3_CATALOG_RUNTIME=true
DATA_PLATFORM_LAYER3_CATALOG_CURSOR_SECRET_FILE=.secrets/data-platform-foundation-dev/l3-catalog-cursor-key
DATA_PLATFORM_ENABLE_LAYER3_CURATED_RUNTIME=true
DATA_PLATFORM_ENABLE_LAYER3_VECTOR_RUNTIME=true
DATA_PLATFORM_ENABLE_LAYER3_GRAPH_RUNTIME=true
DATA_PLATFORM_LAYER3_GRAPH_URI=neo4j+s://<instance>.databases.neo4j.io
DATA_PLATFORM_LAYER3_GRAPH_USERNAME=<username>
DATA_PLATFORM_LAYER3_GRAPH_PASSWORD_FILE=.secrets/data-platform-foundation-dev/neo4j-password
DATA_PLATFORM_LAYER3_SYNC_ORGANIZATION_IDS=["thesis-org"]
```

**e) Layer 4 knowledge access** (opt-in; requires Layer 3):

```dotenv
DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME=true
DATA_PLATFORM_LAYER4_UNIFIED_ACCESS_CURSOR_KEY_FILE=.secrets/data-platform-foundation-dev/l4-cursor-key
DATA_PLATFORM_LAYER4_UNIFIED_ACCESS_ORGANIZATION_ID=thesis-org
DATA_PLATFORM_LAYER4_UNIFIED_ACCESS_ROLES=["support_agent"]
DATA_PLATFORM_LAYER4_AUDIT_JOURNAL_FILE=.runtime/audit/layer4-knowledge-access.jsonl
```

**f) Optional — Gemini assist for M06** (without these lines M06 runs in `RULE_ONLY` mode):

```dotenv
DATA_PLATFORM_M06_MODEL_PROVIDER=gemini
DATA_PLATFORM_M06_MODEL_NAME=<gemini-model-name>
DATA_PLATFORM_M06_MODEL_API_KEY_FILE=.secrets/data-platform-foundation-dev/gemini-api-key
DATA_PLATFORM_M06_MODEL_REQUESTS_PER_MINUTE=5     # match the limits of your Google AI Studio plan
DATA_PLATFORM_M06_MODEL_DAILY_REQUEST_LIMIT=200
```

All variables are documented in [`.env.example`](.env.example) and declared, with validation, in
[`settings.py`](src/data_platform/foundation/infrastructure/configuration/settings.py).

### 5.4 Create the secret files

Each secret file contains a single value with no trailing newline. Replace the placeholders with your
own values; the random keys are generated locally.

```powershell
$secrets = ".secrets/data-platform-foundation-dev"
New-Item -ItemType Directory -Force $secrets | Out-Null

function New-SecretFile([string]$Name, [string]$Value) {
    Set-Content -Path "$secrets/$Name" -Value $Value -NoNewline -Encoding ascii
}
function New-RandomKey { uv run python -c "import secrets; print(secrets.token_hex(32))" }

New-SecretFile "operational-password"  "<postgresql-password>"
New-SecretFile "redis-password"        "<redis-password>"          # managed Redis only
New-SecretFile "neo4j-password"        "<neo4j-password>"
New-SecretFile "gemini-api-key"        "<gemini-api-key>"          # optional
New-SecretFile "dev-token"             (New-RandomKey)             # local management / Layer 4 bearer token
New-SecretFile "l3-catalog-cursor-key" (New-RandomKey)
New-SecretFile "l4-cursor-key"         (New-RandomKey)
```

Source credentials (the MongoDB password and the Google service-account JSON) are **not** placed in
files: they are entered once in the console and stored encrypted in the credential vault under
`DATA_PLATFORM_CREDENTIAL_STORE_ROOT`.

> **Never commit** `.env`, `.secrets/` or `.runtime/`. They are listed in `.gitignore`.

### 5.5 Install the dense embedding model (optional, recommended)

M07 profile B loads `BAAI/bge-m3` from a local, checksum-pinned directory
`.runtime/models/BAAI--bge-m3/<revision>/`. Every file is verified by SHA-256 before loading; if the
model is absent, M07 continues with the lexical profile and the console shows why. Download the pinned
revision once (~2.3 GB):

```powershell
uv run python -c "from huggingface_hub import snapshot_download; rev='5617a9f61b028005a4858fdac845db406aefb181'; snapshot_download('BAAI/bge-m3', revision=rev, local_dir=f'.runtime/models/BAAI--bge-m3/{rev}', allow_patterns=['1_Pooling/config.json','config.json','config_sentence_transformers.json','modules.json','pytorch_model.bin','sentence_bert_config.json','sentencepiece.bpe.model','special_tokens_map.json','tokenizer.json','tokenizer_config.json'])"
```

Use `DATA_PLATFORM_M07_MODEL_ROOT` to place the model elsewhere, or `DATA_PLATFORM_M07_DENSE_PROFILE=none`
to disable profile B explicitly.

### 5.6 Prepare the data sources

The sources are configured from the console during the demonstration; only provider-side preparation
is needed beforehand.

* **MongoDB Atlas** — create a database user with read-only access to the target database, add the
  machine's IP address to *Network Access*, and note the SRV host name (e.g.
  `cluster0.xxxxx.mongodb.net`, without `mongodb+srv://` or credentials).
  Details: [docs/runbooks/mongodb-atlas-ui-onboarding.md](docs/runbooks/mongodb-atlas-ui-onboarding.md).
* **Google Drive** — in a Google Cloud project enable the Drive API, create a dedicated service
  account, download its JSON key outside the repository, and share only the document folder with the
  service-account e-mail as *Viewer*. Note the folder ID.
  Details: [docs/runbooks/google-drive-setup.md](docs/runbooks/google-drive-setup.md).

### 5.7 Apply database migrations

```powershell
# Foundation, Layer 1, Layer 2 and the Layer 3 curated store
uv run python -m data_platform.bootstrap migrate

# Opt-in Layer 3 namespaces whose runtime is enabled: catalog, vector (pgvector) and Neo4j graph
uv run python -m data_platform.bootstrap migrate-layer3

# Show the applied heads
uv run python -m data_platform.bootstrap migration-status
```

The expected heads are `f000_0001` (foundation), `l1m03_0002` (Layer 1), `l2w5_0001` (Layer 2),
`l3m01_0004` (curated), `l3m02_0004` (vector) and `l3m04_0002` (catalog). The launcher in §6.1 also
runs `migrate` on every start; `migrate-layer3` is required once, and again after new Layer 3
revisions.

### 5.8 Verify the environment

```powershell
uv run python src/scripts/dev.py doctor          # read-only check of tools and environment file
uv run python src/scripts/m06_model_check.py     # optional: one Gemini request to validate key and model
```

### 5.9 Provision the console accounts

The console is internal: there is no self-registration. Create one account per role once:

```powershell
uv run python src/scripts/seed_management_accounts.py            # dry run
uv run python src/scripts/seed_management_accounts.py --apply    # writes .runtime/management/access-control.json
```

The script prints the random passwords **once** (only scrypt hashes are stored). Accounts:
`admin` (Platform Admin), `operator`, `steward` (Data Steward), `approver`, `reviewer`, `auditor`.
Afterwards the administrator manages roles, account status and passwords in
**Administration → Access Control**. `--force` replaces the file and ends every session.

---

## 6. Running the system

### 6.1 Full runtime (recommended)

A single launcher migrates the database and then starts the API, the Celery workers, the scheduler
and the console, supervising all of them:

```powershell
uv run python src/scripts/dev_management.py
```

| Endpoint | URL |
| --- | --- |
| Control Plane console | <http://127.0.0.1:5173> |
| Management API | <http://127.0.0.1:8000/api/management/v1> |
| Interactive API documentation (OpenAPI) | <http://127.0.0.1:8000/docs> |
| Health | <http://127.0.0.1:8000/health> |

What to expect:

* The launcher selects the `accounts` identity mode: the console opens on its **sign-in page**
  (accounts from §5.9). Without provisioned accounts the gateway answers `ACCOUNTS_NOT_PROVISIONED`.
* The API needs about 30 seconds to compose Layers 1–4; wait for **"Management runtime ready"**.
* The API then warms its read caches in the background (about 2 minutes on the very first start,
  about 20 seconds afterwards). Open heavy screens after the warm-up.
* Each process writes its full output to `.runtime/logs/<process>.log`.
* A crashed child is restarted automatically; more than five exits of one process within ten
  minutes stops the runtime with an explicit error.
* **Ctrl+C** stops the API, every worker and the Vite server; no data is deleted.
* Startup fails explicitly if port 8000 or 5173 is already in use (a stale runtime is still running).

Default worker groups (override with `DATA_PLATFORM_<GROUP>_WORKER_PROCESSES`, at most 16 processes
in total):

| Group | Processes | Queues |
| --- | --- | --- |
| `CONTROL` | 1 | foundation smoke, Layer 1 validation/discovery, M01 workflow |
| `NOSQL_INGESTION` | 1 | M02 MongoDB reads |
| `DOCUMENT_EXTRACTION` | 2 | M03 PDF / DOCX / TXT extraction |
| `M04` | 1 | M04 normalization and recovery |
| `ENTITY_RESOLUTION` | 1 | M05 — **must remain a single worker** (organization-wide blocking index) |
| `DOWNSTREAM` | 1 | M06, M07, M08 |
| `MAINTENANCE` | 1 | maintenance and recovery |
| `LAYER3_CONTROL` | 2 | L3-M04 coordination (sync, route results, outbox, heads) |
| `LAYER3` | 4 | L3-M01 / M02 / M03 materialization |

The launcher also checks the Redis client budget (`DATA_PLATFORM_BROKER_MAX_CLIENTS`, default 256)
before starting. Use `--dry-run` to print the commands without starting anything.

### 6.2 Individual process roles

Each role of the composition root can be started on its own, for example in separate terminals:

```powershell
uv run python -m data_platform.bootstrap api
uv run python -m data_platform.bootstrap worker
uv run python -m data_platform.bootstrap scheduler

# Console only, against an API already running on 127.0.0.1:8000
cd src/frontend/management-web-app; npm run dev
```

### 6.3 Helper scripts

| Script | Purpose |
| --- | --- |
| `src/scripts/dev.py` | `doctor` (toolchain and `.env` safety), `migration-check`, `quality` |
| `src/scripts/dev_management.py` | full local runtime (migrate, API, workers, scheduler, console) |
| `src/scripts/reset_operational_data.py` | dry-run-first reset of all run data in Layers 1–3, the graph and `.runtime` (keeps models and console accounts) |
| `src/scripts/seed_management_accounts.py` | creates the internal console accounts, one per role (§5.9; no self-registration) |
| `src/scripts/sync_layer4_policy_scopes.py` | points the Layer 4 access policy at the scopes Layer 3 currently serves |
| `src/scripts/m06_model_check.py` | validates the Gemini configuration with one request |
| `src/scripts/check_architecture.py`, `src/scripts/verify_contracts.py` | architecture and contract-registry gates |

---

## 7. Demonstration walkthrough

This scenario reproduces the thesis demonstration: both sources are ingested, linked across sources,
enriched, quality-checked, published to Layer 3 and finally queried through Layer 4. Screen names are
those of the console sidebar.

> **Identity.** Sign in as `admin` to run the whole scenario (the administrator holds every
> feature), or as the account of the role that owns a step (e.g. `operator` for stages, `approver` for
> publishing, `reviewer` for reviews). Screens and commands a role was not granted appear locked.
> Every write action asks for confirmation; refreshing a page never starts work.

### Step 0 — Start from a clean state *(optional)*

To repeat the demonstration from empty stores (source data in Atlas and Drive is never touched):

```powershell
# 1. Stop dev_management.py with Ctrl+C, then preview what will be removed
uv run python src/scripts/reset_operational_data.py --keep-model-cache
# 2. Apply (must end with verification=CLEAN)
uv run python src/scripts/reset_operational_data.py --keep-model-cache --apply --confirm DELETE_OLD_RUNTIME_DATA
# 3. Start again
uv run python src/scripts/dev_management.py
```

`--keep-model-cache` keeps the cached Gemini answers so a re-run needs no model quota for unchanged
documents. See [docs/runbooks/fresh-run.md](docs/runbooks/fresh-run.md).

### Step 1 — Register the sources (Layer 1)

1. **Sources → Create source** (`/sources/new`): choose **MongoDB Atlas**; enter a source key,
   display name and owner, the database user and password, the SRV host and the database name.
   Review the masked summary and create the source.
2. Repeat for **Google Drive**: upload the service-account JSON (only masked identity information is
   shown afterwards) and enter the root folder ID.
3. On each **Source details** (`/sources/:id`) page, click **Validate**, wait for `SUCCEEDED`, then
   **Discover**. Collections (MongoDB) and files (Drive) appear as assets.

### Step 2 — Approve and publish

4. **Approvals & Publishing** (`/sources/approvals`): confirm or exclude assets marked `NEEDS_REVIEW`,
   approve the candidate and click **Publish manifest** for each source.

Publishing triggers Layer 2 automatically: **M02** (MongoDB) or **M03** (Drive) and then **M04** run
for every asset. Follow the progress in **Processing Runs** (`/pipeline/runs`) and **Processing run details**
(step grid, DAG, outputs). Every run stops after M04 by design.

### Step 3 — Open the manual stages

5. **Stage Orchestration** (`/pipeline/stages`), in this order:
   1. **M05 Entity Resolution** on *both* sources together (a cohort of at least two sources is
      required so that cross-source links are found in one pass).
   2. **M06 Semantic Extraction**.
   3. **M07 Chunking & Embedding** (documents only), then **Build index** (build the corpus index).
   4. **M08 Quality Review** — judge the MongoDB run first, then the document run.

Later stages never recompute earlier work (REPLAY reuses recorded effects); re-running a stage
invalidates only the stages after it.

### Step 4 — Inspect the processing results

6. **Outputs**:
   * **Entities** (`/outputs/entities`) and **360° Profile** — canonical customers, orders and tickets,
     and the documents that mention them (cross-source links).
   * **Semantics** (`/outputs/semantics`) — document types, topics, claims, policy references.
   * **Chunks & Search** (`/outputs/chunks`) — chunks with citations and a demonstration search
     comparing lexical, dense and hybrid retrieval.

### Step 5 — Quality gate and human review

7. **Quality Dashboard** (`/quality`) and the run reports: the MongoDB run is expected to `PASS`; the
   document run is `REVIEW_REQUIRED`, with the M06 results that need a person.
8. **Review Workspace** (`/quality/review`): decide M05 pairs and M08 items
   (`J`/`K` move, `A` accept, `R` reject, `E` evidence). Decisions are final and are published in the
   **next** manifest version after M08 is re-run.

### Step 6 — Layer 3 publication and lineage

9. **Data Catalog** (`/catalog`): wait until both scopes show **Synced** — Layer 3
   synchronizes on its own through the `LAYER3_CONTROL` and `LAYER3` workers.
10. **Manifest**, **Lineage** (`/catalog/lineage`) and **Knowledge Store Sync** (`/catalog/storage`) show the
    routing of each manifest group to the stores, store health and the lineage trace.

### Step 7 — Authorize the new scopes in the Layer 4 policy (required)

The access policy grants **exact** scope keys (`run-lineage:<root run id>`), and every fresh run
creates new ones; until the policy is updated, every query is denied with `L4_ACCESS_DENIED`.

```powershell
uv run python src/scripts/sync_layer4_policy_scopes.py          # dry run: shows the change
uv run python src/scripts/sync_layer4_policy_scopes.py --apply  # writes src/config/layer4/access-policy.json and raises its revision
```

Then restart `dev_management.py` (the policy file is read once at start).

### Step 8 — Governed knowledge query (Layer 4)

11. **Knowledge Query** (`/catalog/query`):
    * purpose `CUSTOMER_SUPPORT`, mode `STRUCTURED`, kind `CUSTOMER`, a customer code (e.g.
      `QH-CUST-000026`) and both scopes;
    * mode `GRAPH` for the customer's relationships;
    * mode `HYBRID` with a Vietnamese free-text question on the document scope.

    Each answer shows its status (`ANSWERED` / `PARTIAL`), the policy decision, the bound snapshot,
    the results with masked personal data, and the evidence with citations.

### Step 9 — Monitoring, governance and audit

12. **System Health** (`/monitoring/health`), **Alerts & Errors**, **Policies**
    (`/governance/policies`) and **Audit Log** (`/audit`).
13. *(administrator)* **Access Control** (`/administration/access-control`): lock a command for a
    role (e.g. *Control processing runs* for Operator) and save; signed in as that role, the
    command is disabled within 15 seconds and the gateway answers `FEATURE_LOCKED`.

### Expected results

| Check | Expected |
| --- | --- |
| System health | all components `up`; migration `compatible`; Layer 3 stores `3/3 UP`; Layer 4 `5/5` |
| Quality | both runs evaluated; MongoDB `PASS`; documents `REVIEW_REQUIRED` |
| Data Catalog | both scopes `Synced` |
| Knowledge Query | `ANSWERED` or `PARTIAL` with evidence — never `L4_ACCESS_DENIED` |
| Audit | the commands issued during the session |

The complete screen-by-screen guide is
[docs/runbooks/management-user-guide.md](docs/runbooks/management-user-guide.md).

---

## 8. Testing and quality gates

### 8.1 Backend

```powershell
uv run python src/scripts/dev.py quality
```

This single gate runs, in order: frozen-environment check, `ruff format --check`, `ruff check`,
`mypy` (strict), the architecture rules, the executable contract registry and the full pytest suite
with branch coverage. Individual checks:

```powershell
uv run ruff check .
uv run mypy
uv run python src/scripts/check_architecture.py
uv run python src/scripts/verify_contracts.py
uv run pytest tests/layer2_processing --no-cov -q        # one layer, without the coverage threshold
```

Tests are organized as `tests/<layer>/<module>/<kind>/` (plus `tests/foundation` and `tests/architecture`) and use the markers
`unit`, `contract`, `integration`, `security`, `architecture`, `e2e` and `performance`. Architecture
tests ([`tests/architecture/test_boundaries.py`](tests/architecture/test_boundaries.py)) enforce that:

* foundation and shared code do not import any layer;
* domain packages are framework-free;
* layers communicate only through versioned public contracts;
* a Layer 2 module reads another only through its `public` package;
* contracts are versioned and ORM-free.

See [docs/architecture/boundaries.md](docs/architecture/boundaries.md).

### 8.2 Frontend

```powershell
cd src/frontend/management-web-app
npm run typecheck
npm run lint
npm run test          # Vitest unit and component tests
npm run test:a11y     # accessibility checks (axe-core)
npm run build         # type-check and production build into dist/
```

### 8.3 Full test campaign and report

The campaign runner executes every lane and writes a dated report under `tests/reports/`:

```powershell
uv run python tests/run_all.py                # lanes L0 (static), L1 (backend + frontend), L2 (services)
uv run python tests/run_all.py --lanes L1     # backend without services, console and accessibility
```

Lane L2 starts its own disposable PostgreSQL + pgvector, Redis, Neo4j and MongoDB containers (Docker
Desktop, Linux containers) and never reads `.env` or `.secrets`. How to run single lanes and read
the report (in Vietnamese): [tests/README.md](tests/README.md).

---

## 9. Configuration reference

The most relevant settings; every variable is prefixed with `DATA_PLATFORM_`.

| Variable | Default | Meaning |
| --- | --- | --- |
| `PROFILE` | — (required) | `development`, `test`, `ci`, `checkpoint`, `production_like`; CI and production-like profiles keep incomplete capabilities fail-closed |
| `ENVIRONMENT_ID`, `TENANT_ID` | — (required) | environment name and organization identifier used by the runtime |
| `BIND_HOST` / `API_PORT` | `127.0.0.1` / `8000` | API address |
| `OPERATIONAL_IDENTITY__HOST/PORT/DATABASE`, `OPERATIONAL_USER`, `OPERATIONAL_PASSWORD_FILE` | — | PostgreSQL connection |
| `BROKER_URL` or `BROKER_HOST/PORT/DATABASE/USER/PASSWORD_FILE/TLS` | — | Redis broker |
| `BROKER_MAX_CLIENTS` | `256` | Redis connection budget checked by the launcher |
| `SECRET_ROOT`, `CREDENTIAL_STORE_ROOT` | `.secrets/…` | secret files and the encrypted source-credential vault |
| `ENABLE_LAYER2_RUNTIME`, `LAYER2_CONTENT_ROOT` | `true`, `.runtime/layer2` | Layer 2 runtime and its encrypted content store |
| `M06_MODEL_*` | unset | optional Gemini assist for M06 (provider, model, key file, pacing) |
| `M07_DENSE_PROFILE`, `M07_MODEL_ROOT` | `bge-m3`, `.runtime/models` | dense embedding profile and model location |
| `ENABLE_LAYER3_{CATALOG,CURATED,VECTOR,GRAPH}_RUNTIME` | `false` | Layer 3 stores (opt-in) |
| `LAYER3_GRAPH_URI/USERNAME/PASSWORD_FILE` | — | Neo4j connection |
| `LAYER3_SYNC_ORGANIZATION_IDS` | tenant id | organizations whose manifests are synchronized |
| `ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` | `false` | Layer 4 knowledge API (opt-in) |
| `LAYER4_UNIFIED_ACCESS_ORGANIZATION_ID`, `…_ROLES` | — | server-owned identity of Layer 4 callers |
| `MANAGEMENT_IDENTITY_MODE` | `development_headers` (launcher: `accounts`) | `accounts`: console sign-in with internal accounts and the per-role feature matrix; `local_token`: the bearer token from `DEV_TOKEN_FILE` (entered in **Settings**); `development_headers`: browser headers, safe only on 127.0.0.1 |
| `MANAGEMENT_ACCESS_FILE`, `MANAGEMENT_SESSION_SECRET_FILE`, `MANAGEMENT_SESSION_TTL_MINUTES` | `.runtime/management/…`, `480` | accounts and role permissions, session-signing key, session lifetime |
| `<GROUP>_WORKER_PROCESSES` | see §6.1 | number of worker processes per group |

The Layer 4 access policy — purposes, granted scopes and modes, data classifications and masking
obligations — is defined in [`src/config/layer4/access-policy.json`](src/config/layer4/access-policy.json).

---

## 10. Troubleshooting

| Symptom | Cause and remedy |
| --- | --- |
| `port 8000 or 5173 is already in use` at start | A previous runtime is still running. Stop it with Ctrl+C in its terminal and start again. |
| `/monitoring/health` shows migration *incompatible* | Run `bootstrap migrate` and `bootstrap migrate-layer3` (§5.7). |
| A Layer 3 store is `NOT_CONFIGURED` or routes stay `QUEUED` | The store's `ENABLE_LAYER3_*` flag is off, its migration is missing, or a dependency (pgvector, Neo4j) is unreachable. |
| Every Knowledge Query returns `L4_ACCESS_DENIED` | The policy does not grant the new scopes; run `sync_layer4_policy_scopes.py --apply` and restart (§7, step 7). |
| M05 cannot start (`L2-M05-MULTI-SOURCE-REQUIRED`, `L2-M05-NORMALIZATION-INCOMPLETE`) | Start M05 on both sources together, after both runs have completed M04. |
| M07 shows the dense profile as unavailable | The `bge-m3` files are missing or fail checksum verification; repeat §5.5. M07 continues with the lexical profile. |
| M06 produces only rule-based results | No Gemini key is configured, or the daily quota is exhausted (M06 then falls back to rules). Check with `src/scripts/m06_model_check.py`. |
| An M02/M03 retry fails after 24 hours | Layer 1 read references expire after 24 h; use **Send to processing** on the source details page, which issues a fresh reference. |
| The launcher refuses to start because of the Redis budget | Reduce the worker groups or raise `DATA_PLATFORM_BROKER_MAX_CLIENTS` to match the broker plan. |
| A screen loses its styling while Vite runs | Save the affected CSS file again or restart the launcher. |
| A process exits repeatedly | Read `.runtime/logs/<process>.log`. |
| Sign-in says no accounts are provisioned | Run `src/scripts/seed_management_accounts.py --apply` (§5.9), then restart `dev_management.py` (the file is opened at start). |
| A forgotten password, or `ACCOUNT_TEMPORARILY_LOCKED` | The administrator resets it in **Access Control**; five failed attempts lock sign-in for 60 seconds. |
| A menu item or button shows a lock / `FEATURE_LOCKED` | The administrator has not granted it to your role (**Access Control**). |

More cases: [docs/runbooks/troubleshooting.md](docs/runbooks/troubleshooting.md).

---

## 11. Known limitations

The following limitations are stated deliberately, as they are also discussed in the thesis:

* **Identity.** Sign-in uses internal accounts kept in a local file (`accounts` mode, scrypt hashes,
  HMAC session tokens) with a per-role feature matrix edited by the administrator; there is no OIDC /
  SSO integration, and the default `development_headers` mode still trusts browser headers (safe only
  because the API binds to `127.0.0.1`).
* **Connector and format coverage.** Only the MongoDB route of M02 and PDF / DOCX / TXT in M03 are
  implemented; OCR and further providers are planned.
* **Entity resolution.** Score-based automatic linking is disabled; only deterministic tiers link
  automatically, and the rest goes to review.
* **Review → manifest v2 only on test infrastructure.** Approving review items → re-running M08 →
  manifest v2 → Layer 3 → Layer 4 passed the system test TC-SYS-004 on disposable infrastructure
  (CURRENT queries answer from v2), not yet on the development data set; a PINNED query for the
  superseded v1 is refused (`L4_SNAPSHOT_UNAVAILABLE`) rather than served.
* **Lineage and metrics.** Layer 3 does not yet compute publication-lag figures; evidence pointers of
  document chunks carry no page locator.
* **Audit.** The Layer 4 access audit is an append-only journal, not a tamper-proof store; Layer 3
  emits no audit events.
* **Test report.** The final report (`tests/reports/final_20261202-210157_c6076c6`, commit `c6076c6`)
  measured combined coverage 85.4 % (line 89.4 %, branch 67.6 %) and met 108 of 123 exit conditions:
  3 failed (a 60-second Redis outage leaves a queued task unfinished, the secret scan, and
  cross-source entities reaching the graph without edges between them), 5 passed partially, 4 wait
  for owner-labelled gold data and 3 are out of scope. Format, lint, strict typing, architecture and
  contract checks pass.
* **Formal acceptance.** No production-like acceptance (isolated environment, live-provider
  sign-off) has been run; status words such as `DRAFT` in module READMEs refer to that formal
  acceptance, not to missing code.

---

## 12. Further documentation

| Document | Content |
| --- | --- |
| [docs/architecture/system-overview.md](docs/architecture/system-overview.md) | Current end-to-end design (authoritative) |
| [docs/architecture/boundaries.md](docs/architecture/boundaries.md) | Dependency and module-boundary rules |
| [docs/module-status.md](docs/module-status.md) | Implementation and verification status per module |
| [docs/version-matrix.md](docs/version-matrix.md) | Pinned versions and migration heads |
| [docs/runbooks/local-development.md](docs/runbooks/local-development.md) | Local runtime details |
| [docs/runbooks/management-user-guide.md](docs/runbooks/management-user-guide.md) | Operator guide to sign-in and all 31 screens |
| [docs/runbooks/fresh-run.md](docs/runbooks/fresh-run.md) | Reset and redo the whole flow |
| [docs/design/layer5/](docs/design/layer5/README.md) | Control Plane UI design and screen ↔ API integration log |
| [docs/adr/](docs/adr/) | Architecture decision records |
| [specs/](specs/) | Per-module as-built specification, design, data model and quickstart (Vietnamese), plus versioned contracts |
| [references/](references/README.md) | Core papers the design builds on (PDF), mapped to the modules that use them |

When documents disagree, the code and tests win, followed by the current-state documents above;
ADRs record decisions as of the date they were written.

---

## 13. Author and license

Developed by **Đặng Quang Huy** as an undergraduate thesis project.

No open-source license is granted; all rights are reserved by the author. Third-party components are
used under their own licenses (for example, `BAAI/bge-m3` is distributed under the MIT license).

