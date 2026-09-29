# F000–F009 version and platform matrix

This matrix is derived from the frozen lock, container manifests, and CI workflow in the same
checkout. Final evidence records the exact release revision and manifest checksums. Application
and package changes require a new frozen lock and quality evidence; mutable container tags and
floating GitHub Actions are not accepted.

## Toolchain and packages

| Component | Pinned/tested version | Source of truth |
| --- | ---: | --- |
| Python runtime | 3.12.11 | `pyproject.toml`, Dockerfile, CI |
| uv | 0.12.7 | `pyproject.toml`, Dockerfile, CI |
| FastAPI / Uvicorn | 0.141.1 / 0.52.4 | frozen project dependencies |
| Pydantic / pydantic-settings | 2.13.5 / 2.15.0 | frozen project dependencies |
| SQLAlchemy / Alembic / psycopg | 2.0.52 / 1.19.2 / 3.3.5 | frozen project dependencies |
| Celery / Redis Python client | 5.6.3 / 6.4.0 | frozen project dependencies |
| boto3 / botocore / s3transfer | 1.43.93 / 1.43.94 / 0.19.2 | frozen F002 project dependencies |
| pypdf | 6.18.1 | frozen F002 project dependencies |
| python-docx | 1.2.0 | frozen F004 P1 DOCX parser dependency |
| HTTPX / PyYAML | 0.28.1 / 6.0.3 | frozen F003 metadata acquisition/parsing dependencies |
| OpenAPI Spec Validator / referencing | 0.8.5 / 0.37.0 | frozen F003 OpenAPI validation/reference dependencies |
| MCP Python SDK | 1.29.0, no CLI extras | frozen F003 dependency aligned to MCP 2025-11-25 |
| RFC 8785 canonical JSON | 0.1.4 | frozen F003 fingerprint dependency |
| Ruff / mypy / pytest | 0.16.6 / 2.3.1 / 9.1.1 | frozen development group |
| detect-secrets | 1.5.0 | frozen development group |
| Docker Engine observed on authoring host | 29.7.2 | `docker --version`, 2026-09-12 |
| Docker Compose observed on authoring host | 5.5.1 | `docker compose version`, 2026-09-12 |

The plain host `python` is not authoritative; all project Python commands run through pinned
uv and resolve Python 3.12.11.

## F003 Protocol and Canonicalization Profiles

| Capability | Pinned profile | F003 boundary |
| --- | --- | --- |
| OpenAPI metadata discovery | OpenAPI Description 3.1.1 | Explicit managed reference or approved HTTPS document only |
| MCP capability discovery | Protocol revision 2025-11-25 | Streamable HTTP or allowlisted trusted stdio; initialization/listing only |
| F003 metadata fingerprint | `sha256-jcs-f003-v1` | SHA-256 over RFC 8785/JCS semantic projection |

F001/F002 fingerprint algorithms and identifiers are not migrated or recomputed. F003 does not
support REST business invocation, MCP resource content reading, prompt expansion or MCP tool
invocation.

## F004 Parser, Index and Retrieval Profiles

| Capability | Pinned profile | F004 boundary |
| --- | --- | --- |
| HTTP API | schema `4.0` (`/api/v4`) | Index Document and Retrieve Context only; v1–v3 unchanged |
| Queue task | `Layer1OperationTaskV2` schema `2.0` | `index_document` references only; task v1 unchanged |
| ContextPackage | schema `4.0` | Evidence handoff; no classification fields |
| PDF text parser | `parser.pdf-text-pypdf.v1` | `pypdf==6.18.1`; extractable text; no OCR |
| DOCX parser | `parser.docx-python-docx.v1` | `python-docx==1.2.0` |
| Markdown/TXT parser | `parser.markdown-txt.v1` | first-party walker; no extra library |
| Chunker | `chunker.structure-f004.v1` | 400–800 tokens target, ~80 overlap; structure-aware |
| Lexical index | `lexical.postgres-fts-simple.v1` | PostgreSQL `simple` FTS plus exact-term table |
| Semantic index | `embedding.disabled.v1` | P1 default; retrieval_method `LEXICAL_ONLY` |
| Indexing policy | `indexing-policy-f004-v1` | P1 formats; lexical-only |
| Retrieval policy | `retrieval-policy-f004-v1` | top_k 8, min_score 0.45, max 3 chunks/doc, max 20 expansion terms |
| Fusion | `retrieval.fusion-f004-v1` | Ready for a later embedding adapter; unused in P1 |

F004 does not pin an embedding model, vector database, OCR engine, or Docling/Tika stack.

## F005 Classification Profiles

| Capability | Pinned profile | F005 boundary |
| --- | --- | --- |
| HTTP API | schema `5.0` (`/api/v5`) | Semantic classification only; v1–v4 unchanged |
| Queue task | `Layer1OperationTaskV3` schema `3.0` | `classify_asset` references only; task v1/v2 unchanged |
| AnnotationProposal | schema `5.0` | Proposal handoff to F006; no `VERIFIED` |
| Rule engine | `rules-f005-v1` | Deterministic RuleSignals; no LLM in rule stage |
| Glossary snapshot | `glossary-f005-v1` | Read-only closed taxonomy file; no term CRUD |
| Classification policy | `classification-policy-f005-v1` | Weights 0.30/0.25/0.25/0.20; no-evidence cap 0.49 |
| Prompt template | `prompt-classify-f005.v1` | Versioned assemble; wording not pinned as a model |
| Output schema | `classification-output-f005.v1` | Structured claims matching proposal contract |
| LLM default | `llm.disabled.v1` | P1 default; RULE_* modes and missing credential |
| LLM tests/demo | `llm.fake-structured.v1` | No network; gold FULL path |
| LLM optional cloud | `llm.openai-compatible.v1` | Existing HTTPX only; model ID must be pinned in settings, never `latest` |
| Fuzzy match | `difflib.SequenceMatcher` threshold 0.88 | No RapidFuzz; exact match still wins |

F005 does not pin a cloud model in this matrix until FULL cloud is enabled in settings. It does
not add LangChain, LangGraph, an OpenAI SDK, instructor, RapidFuzz, or a glossary service.

## F006 Review Profiles

| Capability | Pinned profile | F006 boundary |
| --- | --- | --- |
| HTTP API | schema `6.0` (`/api/v6`) | HITL review only; v1–v5 unchanged |
| Review policy | `review-policy-f006-v1` | First-time verification; approval count 1; 48h SLA due stored; `no_auto_approve` |
| Reviewer directory | `reviewers-f006-v1` | Seed actors/roles/domains; not an IdP |
| Owner/retention refs | `owners-retention-f006-v1` | Controlled IDs for edits; no glossary CRUD |
| Outbox / events | schema `6.0` | `review.*` reference-only payloads |
| Publish eligibility | schema `6.0` | Command for F007; not catalog publication |
| Verified annotation | schema `6.0` | Human decision only; proposal F005 immutable |
| Queue task | none | No task v4; claim/decide are sync HTTP |

F006 does not pin OpenMetadata, a UI framework, an SLA worker, maker-checker dual approval, or
notification channels. Restricted `required_approval_count` stays 1 in this profile so P2 quorum
can raise it without a new HTTP version.

## F007 Catalog Publication Profiles

| Capability | Pinned profile | F007 boundary |
| --- | --- | --- |
| HTTP API | schema `7.0` (`/api/v7`) | Catalog publication and ProcessingPlan read; v1–v6 unchanged |
| Queue task | `CatalogPublicationTaskV7` schema `7.0` | `catalog_publish` by `publication_id` only; task v1/v2/v3 unchanged |
| Publication policy | `publication-policy-f007-v1` | VERIFIED allowed; provisional off; no ETag overwrite |
| Catalog mapping | `catalog-mapping-f007-v1` | SQL TABLE/VIEW only; PDF/REST/MCP `supported: false` |
| Catalog adapter default | `catalog.fake.v1` | In-process FQN/ETag/503/conflict; no OpenMetadata SDK |
| Catalog adapter optional | `catalog.openmetadata-rest.v1` | Existing HTTPX only; not default in P1 |
| Projection fingerprint | `sha256-jcs-f007-v1` | SHA-256 over RFC 8785/JCS desired catalog projection |
| ProcessingPlan | schema `1.0` | READY after catalog success; Layer 2 contract; not executed |
| Outbox / events | schema `7.0` (+ published `1.0`) | `catalog.publication_*`, `layer1.asset.published` |
| Publisher directory | `publishers-f007-v1` | Seed `catalog:publish`; not an IdP |

F007 does not pin an OpenMetadata server image, official OM client library, Kafka, or Layer 2
extraction. P1 gold set is A, B, F, and G. Fixtures C–E remain P3 mapping keys in the mapping
file. Layer 2 intake begins in F008.

## F008 Layer 2 Intake Profiles

| Capability | Pinned profile | F008 boundary |
| --- | --- | --- |
| HTTP API | schema `1.0` (`GET /api/v1/layer2/runs/{run_id}`) | Status only; no POST create-run; Layer 1 `/api/v1` sources unchanged |
| Queue task | `Layer2IntakeTaskV1` schema `1.0` | `intake_published_asset` embeds `layer1.asset.published` `1.0` only |
| Queue name | `layer2.intake.v1` | Celery/Redis existing broker; no Kafka |
| Intake policy | `intake-policy-f008-v1` | VERIFIED + READY; PostgreSQL TABLE/VIEW; `STRUCTURED_EXTRACTION` |
| Reader directory | `readers-f008-v1` | Seed `layer2:run:read`; not an IdP |
| Event hash | `sha256-jcs-f008-event-v1` | SHA-256 over RFC 8785/JCS public event JSON |
| Workflow definition | `intake-workflow-f008-v1` | Snapshot version pin; no extractor |
| ProcessingPlan consumer | runtime view schema `1.0` | Exact plan version; no extra event fields |
| Inbound event | `layer1.asset.published` schema `1.0` | Strict; no `plan_fingerprint` on event |
| Migration head | `f008_0001` | Schema `layer2_processing`; table `alembic_version_layer2` |

F008 does not pin LangGraph, Polars, Pandera, Docling, OCR, embeddings, or a live OpenMetadata
cluster. It does not execute SQL against the CRM source. P1 gold set is the 22 intake fixtures
in `infra/fixtures/intake/gold-expectations.json`. Structured extraction begins in F009.

## F009 Structured Processing Profiles

| Capability | Pinned profile | F009 boundary |
| --- | --- | --- |
| HTTP API | schema `1.0` additive (`GET /api/v1/layer2/runs/{run_id}`, optional quality-report) | Layer 2 `v1` only; not `/api/v9`; F008 required fields unchanged |
| Queue task | `Layer2StructuredProcessingTaskV1` schema `1.0` | Reference-only (`tenant_id`, `run_id`, `command_id`, `correlation_id`, `route`) |
| Queue name | `layer2.structured.v1` | Existing Celery/Redis worker; intake queue `layer2.intake.v1` unchanged |
| Dispatch task | `data_platform.layer2.dispatch_outbox` | Claims F008 `enqueue_structured_extraction`; no Kafka |
| Extraction profile | `extraction-profile-f009-v1` | Gold object `public.customer`; cursor `id`; `batch_size=3`; no `SELECT *` |
| Normalization ruleset | `customer-normalize-f009-v1` | Per-record only; no entity merge; stdlib Unicode NFC |
| Quality policy | `quality-policy-f009-v1` | Max quarantine ratio `0.20`; min accepted records `1` |
| Source binding | `source-bindings-f009-v1` | Opaque `secret_alias`; role `layer2_customer_reader`; no Layer 1 credentials |
| Completed event | `layer2.structured_processing.completed` schema `1.0` | Reference-only; persist `PENDING` for F012; not on dataset `FAIL` |
| Artifact staging | MinIO/S3 prefix `layer2/structured/` | NDJSON/JSON; checksum SHA-256; no new store platform |
| Migration head | `f009_0002` | Revises `f008_0001`; schema `layer2_processing`; do not edit `f008_0001` |

F009 does not pin Polars, Pandera, LangGraph, phonenumbers, Kafka, or Layer 3 storage. P1 gold
set is the 27 fixtures in `infra/fixtures/structured/gold-expectations.json`. Happy-path run
status is `READY_FOR_ENTITY_RESOLUTION`, never whole-run `SUCCEEDED`.

## OCI manifest digests

| Image | Immutable manifest digest |
| --- | --- |
| uv 0.12.7 build image | `sha256:95f2aa1fe59274951cfe9b0cbc7972e879ff1004bc8945d130a32eb0dbd85945` |
| Python 3.12.11 slim-bookworm | `sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7` |
| PostgreSQL 17.11 bookworm | `sha256:051f7b7b3abdd564d5d1bd1e8c4b9c1b6e77087d1dd22020ede611c096a272e0` |
| Redis 7.4.11 bookworm | `sha256:71da9275c5f3fcb97d0fa0c8c5b36cc995327265420f17a04bfd544f458059f7` |
| MinIO RELEASE.2025-09-07T16-13-09Z, Linux amd64 | `sha256:a1a8bd4ac40ad7881a245bab97323e18f971e4d4cba2c2007ec1bedd21cbaba2` |

The MinIO digest is the Linux amd64 manifest from the official `quay.io/minio/minio`
repository. It is an F002 local/test acceptance fixture, not a production object-store
recommendation.

The locally built API/worker image is one artifact tagged per Compose project. Its content ID,
source revision, build timestamp, application version, and supported migration head are
captured by bootstrap evidence rather than pinned globally in this document.

## GitHub Actions

| Action | Release label | Commit SHA |
| --- | --- | --- |
| `actions/checkout` | v4.2.2 | `11bd71901bbe5b1630ceea73d27597364c9af683` |
| `astral-sh/setup-uv` | v10.0.1 | `20cfd1bf945f4377ade1205e4dbc17946fc9a30d` |
| `actions/upload-artifact` | v4.6.2 | `ea165f8d65b6e75b540449e92b4886f43607fa02` |

## Supported platform evidence

| Platform | Intended support | Automated evidence | Independent walkthrough |
| --- | --- | --- | --- |
| Ubuntu 24.04, Linux x86-64 | Required | GitHub Actions quality/integration workflow | Pending `artifacts/f000/us9-linux-walkthrough.json` |
| WSL2 + Docker Desktop, x86-64 | Required | Shared CLI/Compose contract tests | Pending `artifacts/f000/us9-wsl2-walkthrough.json` |
| Native Windows PowerShell | Authoring/diagnostics only | Contract and unit tests may run through uv | Not an F000 acceptance target |

“Pending” is intentional: a checked-in workflow or author self-test is not a substitute for a
real independent reviewer executing the clean-bootstrap guide.
