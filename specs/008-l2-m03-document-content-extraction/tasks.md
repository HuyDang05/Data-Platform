---
description: "Dependency-ordered implementation tasks for L2-M03 Document Content Extraction"
---

# Tasks: L2-M03 — Document Content Extraction

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`,
`traceability.md`, and `.specify/memory/constitution.md`.  
**Owner**: Layer 2 / L2-M03 (`data_platform.layer2.document_extraction`).  
**Rule**: Execute by architecture dependency. Google Drive uploaded PDF/DOCX/TXT is the only MVP
path. M03 never performs OCR/image extraction, exports Google-native documents, handles CSV/
SharePoint/S3, normalizes data, assigns business meaning, invokes an LLM, imports cross-module
internals, writes Layer 3 production storage or publishes partial documents.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.
`[P]` means the task can run in parallel only after its listed prerequisites are complete.

## Phase 1 — Contract and owner-convergence checkpoint

- [X] T001 [C] Record the parallel Layer 1 file-reader v2 decision, v1 preservation window, current-authorizer requirement and M03-only-v2 consumer rule in `docs/adr/ADR-L1-L2-003-google-drive-immutable-file-reader.md` [L2-M03-BR03–L2-M03-BR08, L2-M03-NFR11]
- [X] T002 [C] Define `FileAssetReadRequestV2`, immutable descriptor/handle/chunk, exact binding digest, required modified time/MD5 and public reader protocol in `src/data_platform/layer1/contracts/v2/file_asset_read.py` [L2-M03-BR02–L2-M03-BR08, L2-M03-BR20]
- [X] T003 [C] Export only reviewed Layer 1 v2 file-reader public types without provider, credential, repository or ORM types in `src/data_platform/layer1/contracts/v2/__init__.py` [L2-M03-BR05, L2-M03-NFR03]
- [X] T004 [C] Define the owner-versioned current/historical publication authorization protocol used by every v2 open/chunk call in `src/data_platform/layer1/contracts/v2/current_file_authorization.py` [L2-M03-BR02–L2-M03-BR08]
- [X] T005 [C] Add strict Draft 2020-12 request/descriptor/handle/chunk/error shapes for file-reader v2 in `specs/003-l1-m03-validation-discovery/contracts/file-asset-read-boundary-v2.schema.json` [L2-M03-BR06–L2-M03-BR08, L2-M03-NFR11]
- [X] T006 [P] [C] Add valid PDF/DOCX/TXT open/chunk, resume, current-revoke, metadata-drift and immutable-evidence-missing examples in `specs/003-l1-m03-validation-discovery/contracts/examples/file-asset-read-boundary-v2.json` [L2-M03-BR03, L2-M03-BR06–L2-M03-BR11]
- [X] T007 [C] Add an initial M01 `L2-M03`/`EXTRACT_DOCUMENT` command fixture with exact Drive source handoff and body-free fields in `specs/006-l2-m01-processing-orchestrator/contracts/examples/processing-step-command-m03-v1.json` [L2-M03-BR01–L2-M03-BR04, L2-M03-NFR02]
- [X] T008 [P] [C] Add an M01 M03 retry fixture carrying the last committed extraction checkpoint while preserving semantic effect key and increasing fence in `specs/006-l2-m01-processing-orchestrator/contracts/examples/processing-step-command-m03-resume-v1.json` [L2-M03-BR20–L2-M03-BR24, L2-M03-NFR06–L2-M03-NFR07]
- [X] T009 [C] Implement strict source/raw-file/parser provenance, algorithms and safe common public values in `src/data_platform/layer2/document_extraction/public/v1/common.py` [L2-M03-BR02, L2-M03-BR06–L2-M03-BR08, L2-M03-BR18]
- [X] T010 [P] [C] Implement PDF/DOCX/TXT discriminated `CitationLocatorV1` models and structural validators in `src/data_platform/layer2/document_extraction/public/v1/citations.py` [L2-M03-BR13–L2-M03-BR17, L2-M03-AC01–L2-M03-AC02]
- [X] T011 [P] [C] Implement `DocumentVersionV1` and `DocumentElementV1` with complete-only, exact-text, order, checksum and provenance validation in `src/data_platform/layer2/document_extraction/public/v1/documents.py` [L2-M03-BR13–L2-M03-BR19, L2-M03-BR25, L2-M03-BR30]
- [X] T012 [P] [C] Implement `ExtractionCheckpointV1` phase/position unions, immutable binding and terminal-chain validation in `src/data_platform/layer2/document_extraction/public/v1/checkpoints.py` [L2-M03-BR20–L2-M03-BR25]
- [X] T013 [P] [C] Implement sealed batch reference, bound read request, complete document page and `DocumentExtractionBatchReaderV1` protocol in `src/data_platform/layer2/document_extraction/public/v1/reader.py` [L2-M03-BR25, L2-M03-BR31, L2-M03-NFR01–L2-M03-NFR02]
- [X] T014 [C] Register supported contract/parser/route/order/citation/canonicalization versions, MIME/signatures, limits, states and stable reason codes in `src/data_platform/layer2/document_extraction/public/v1/registry.py` [L2-M03-BR09–L2-M03-BR12, L2-M03-BR24–L2-M03-BR30, L2-M03-NFR11–L2-M03-NFR12]
- [X] T015 [C] Export only reviewed M03 v1 contracts and protocols without domain, parser, ORM, content-store or provider types in `src/data_platform/layer2/document_extraction/public/v1/__init__.py` [L2-M03-AC14, L2-M03-AC16]
- [X] T016 [C] Re-export the reviewed v1 surface through `src/data_platform/layer2/document_extraction/public/__init__.py` without implementation leakage in `src/data_platform/layer2/document_extraction/public/__init__.py` [L2-M03-AC16]
- [X] T017 [C] Extend schema/example/Pydantic parity and external `$ref` registry validation for Layer 1 file v2 and every M03 public model in `scripts/verify_contracts.py` [L2-M03-NFR11]
- [X] T018 [P] [T] Add Draft 2020-12/Pydantic parity, unknown-field/major, partial-root, locator-union, checksum and prohibited-body tests in `tests/layer2/contract/document_extraction/test_public_contracts.py` [L2-M03-BR13–L2-M03-BR25, L2-M03-NFR02, L2-M03-NFR11]
- [X] T019 [P] [T] Add Layer 1 v2 producer/M03 consumer fixtures for immutable evidence, mutation, current revocation, cross-binding handle and v1 regression in `tests/layer2/contract/document_extraction/test_layer1_reader_compatibility.py` [L2-M03-BR02–L2-M03-BR08, L2-M03-AC05–L2-M03-AC06]
- [X] T020 [P] [T] Add M01 initial/recovery command consumption and M03 reference-only status production contract tests in `tests/layer2/contract/document_extraction/test_m01_command_status_compatibility.py` [L2-M03-BR01–L2-M03-BR04, L2-M03-BR20–L2-M03-BR25, L2-M03-BR31]
- [X] T021 [P] [T] Add a deterministic M04 protocol consumer that reads only a sealed exact-checksum root and preserves citations/provenance in `tests/layer2/fixtures/document_extraction/m04_protocol_consumer.py` [L2-M03-BR25, L2-M03-BR31, L2-M03-AC14]
- [X] T022 [C] Register Layer 1 file v2 and M03 DRAFT producer/consumer directions and blocker maturity without promoting CP-L2-01/02 in `integration/layer2/contract-registry.md` [L2-M03-NFR10–L2-M03-NFR11]

**Contract checkpoint**: T001–T022 are reviewed and machine-verifiable. Existing Layer 1 v1
fixtures remain valid; M03 accepts only authoritative file v2; M01 remains body-free; M04 can
consume only sealed M03 contracts. This blocks every domain/application implementation task.

## Phase 2 — Framework-free domain

- [X] T023 [D] Implement exact-string `L2-M03-CANONICAL-JSON-V1` serialization, canonical UTC and fixed-point coordinate rules in `src/data_platform/layer2/document_extraction/domain/canonicalization.py` [L2-M03-BR16–L2-M03-BR18, L2-M03-NFR04]
- [X] T024 [P] [D] Implement domain-separated source/raw/parser/document/locator/element/unit/root/status identity and checksum algorithms in `src/data_platform/layer2/document_extraction/domain/identifiers.py` [L2-M03-BR07, L2-M03-BR17–L2-M03-BR22, L2-M03-NFR04]
- [X] T025 [P] [D] Implement fail-closed workflow/source/reference/asset/adapter/file-attestation/parser/checkpoint binding values in `src/data_platform/layer2/document_extraction/domain/bindings.py` [L2-M03-BR01–L2-M03-BR08, L2-M03-BR20]
- [X] T026 [P] [D] Implement immutable extraction policy with MIME/signature routes, included DOCX parts, 100 MiB/4 MiB/unit/time and structural safety bounds in `src/data_platform/layer2/document_extraction/domain/policy.py` [L2-M03-BR09–L2-M03-BR12, L2-M03-BR24, L2-M03-BR26–L2-M03-BR28, L2-M03-NFR05]
- [X] T027 [D] Implement strict PDF/DOCX/TXT citation location values, hierarchy and one-based/range invariants in `src/data_platform/layer2/document_extraction/domain/citations.py` [L2-M03-BR13–L2-M03-BR17, L2-M03-AC01–L2-M03-AC02]
- [X] T028 [D] Implement document, element, reading-order, parent/child, unit receipt and complete-root invariants in `src/data_platform/layer2/document_extraction/domain/documents.py` [L2-M03-BR13–L2-M03-BR19, L2-M03-BR25, L2-M03-BR30]
- [X] T029 [P] [D] Implement immutable materialization/PDF/DOCX/TXT/terminal checkpoint chains with stale/cross-binding/no-advance guards in `src/data_platform/layer2/document_extraction/domain/checkpoints.py` [L2-M03-BR20–L2-M03-BR25]
- [X] T030 [D] Implement `ExtractionSession` transitions, revision/fencing, deadlines, retry budget, terminal outcomes and reopen/resume rules in `src/data_platform/layer2/document_extraction/domain/sessions.py` [L2-M03-BR01, L2-M03-BR20–L2-M03-BR25, L2-M03-NFR06–L2-M03-NFR07]
- [X] T031 [P] [D] Implement raw-file receipt lifecycle, range-chain integrity, full SHA-256 and sealed-before-routing rules in `src/data_platform/layer2/document_extraction/domain/raw_files.py` [L2-M03-BR06–L2-M03-BR08, L2-M03-BR12, L2-M03-BR20–L2-M03-BR23]
- [X] T032 [P] [D] Define bounded complete parser-unit input/result frames with inert text and no executable/tool/network semantics in `src/data_platform/layer2/document_extraction/domain/parser_units.py` [L2-M03-BR13–L2-M03-BR17, L2-M03-BR24–L2-M03-BR30]
- [X] T033 [P] [D] Define stable binding, MIME/signature, empty/encrypted/corrupt, encoding, ZIP/XML, timeout, limit, partial and reference domain errors in `src/data_platform/layer2/document_extraction/domain/errors.py` [L2-M03-BR08–L2-M03-BR12, L2-M03-BR24–L2-M03-BR29, L2-M03-NFR12]
- [X] T034 [D] Export only framework-free M03 domain types in `src/data_platform/layer2/document_extraction/domain/__init__.py` [L2-M03-AC16]
- [X] T035 [P] [D] Implement safe append-only extraction observation/evidence values with complete correlation and no document body in `src/data_platform/layer2/document_extraction/domain/observations.py` [L2-M03-NFR02, L2-M03-NFR09, L2-M03-NFR12]

**Domain checkpoint**: T023–T035 encode bindings, canonical identities, structural locations,
documents, raw receipts, policies, checkpoints and session state without frameworks, provider SDKs,
parser libraries, LLMs or cross-module internals. This blocks T036.

## Phase 3 — Application and ports

- [X] T036 [A] Define the Layer 1 file-v2 request/attestation/range port using public contract values only in `src/data_platform/layer2/document_extraction/ports/file_reader.py` [L2-M03-BR02–L2-M03-BR08]
- [X] T037 [P] [A] Define bounded parser registry/unit/process-runner protocols without concrete parser library types in `src/data_platform/layer2/document_extraction/ports/parsers.py` [L2-M03-BR09–L2-M03-BR17, L2-M03-BR24–L2-M03-BR30]
- [X] T038 [P] [A] Define tenant-scoped command/session/raw/unit/index/checkpoint/document/root/outbox repositories and atomic UoW in `src/data_platform/layer2/document_extraction/ports/persistence.py` [L2-M03-BR18–L2-M03-BR25, L2-M03-NFR01, L2-M03-NFR06–L2-M03-NFR07]
- [X] T039 [P] [A] Define immutable stage/append/seal/open/range/delete-orphan content ports for raw spool, unit and root objects in `src/data_platform/layer2/document_extraction/ports/content.py` [L2-M03-BR07, L2-M03-BR22–L2-M03-BR25, L2-M03-BR31]
- [X] T040 [P] [A] Define strict command/status/outbox transport protocols with no document-body field in `src/data_platform/layer2/document_extraction/ports/messaging.py` [L2-M03-BR22–L2-M03-BR25, L2-M03-BR31, L2-M03-NFR02]
- [X] T041 [P] [A] Define policy lookup, clock, IDs, deadline/watchdog and bounded process execution protocols in `src/data_platform/layer2/document_extraction/ports/runtime.py` [L2-M03-BR12, L2-M03-BR24, L2-M03-BR26–L2-M03-BR28, L2-M03-NFR05–L2-M03-NFR08]
- [X] T042 [P] [A] Define redacted audit/evidence sinks that accept only safe identities/counts/reason codes in `src/data_platform/layer2/document_extraction/ports/audit.py` [L2-M03-NFR02–L2-M03-NFR03, L2-M03-NFR09, L2-M03-NFR12]
- [X] T043 [A] Export the complete M03 port surface without adapter, ORM, broker, parser, Google or Layer 3 implementations in `src/data_platform/layer2/document_extraction/ports/__init__.py` [L2-M03-AC16]
- [X] T044 [A] Define internal reference-only commands/results, verified file, parser unit and seal models in `src/data_platform/layer2/document_extraction/application/models.py` [L2-M03-BR01–L2-M03-BR08, L2-M03-BR20–L2-M03-BR25]
- [X] T045 [P] [A] Implement uniform tenant/consumer authorization and non-disclosing foreign-identity behavior in `src/data_platform/layer2/document_extraction/application/authorization.py` [L2-M03-NFR01]
- [X] T046 [A] Implement transactional M01 command validation, digest/effect dedupe, exact binding checks and session create/resume in `src/data_platform/layer2/document_extraction/application/commands/consume_step.py` [L2-M03-BR01–L2-M03-BR05, L2-M03-BR20–L2-M03-BR22]
- [X] T047 [A] Implement bounded range materialization, per-call reauthorization, chunk verification, spool checkpointing and raw-file terminal seal in `src/data_platform/layer2/document_extraction/application/commands/materialize_file.py` [L2-M03-BR03, L2-M03-BR06–L2-M03-BR08, L2-M03-BR12, L2-M03-BR20–L2-M03-BR23]
- [X] T048 [A] Implement deterministic MIME/signature/container/encoding route selection with no extension-only fallback in `src/data_platform/layer2/document_extraction/application/commands/route_file.py` [L2-M03-BR09–L2-M03-BR15]
- [X] T049 [A] Implement next-unit orchestration: reauthorize, run isolated parser, validate/canonicalize, stage body and request atomic receipt/checkpoint commit in `src/data_platform/layer2/document_extraction/application/commands/extract_next_unit.py` [L2-M03-BR13–L2-M03-BR30]
- [X] T050 [A] Implement terminal count/checksum verification and atomic complete document/root/checkpoint/status seal in `src/data_platform/layer2/document_extraction/application/commands/seal_document.py` [L2-M03-BR18–L2-M03-BR19, L2-M03-BR23–L2-M03-BR25, L2-M03-BR31]
- [X] T051 [A] Implement recovery from materialization/parser checkpoints, prior receipt reuse, orphan reconciliation and deadline/reference guards in `src/data_platform/layer2/document_extraction/application/commands/recover_extraction.py` [L2-M03-BR20–L2-M03-BR25, L2-M03-NFR06–L2-M03-NFR07]
- [X] T052 [P] [A] Implement safe error-to-`ProcessingStepStatusV1` mapping with body-free checkpoint/artifact/evidence references in `src/data_platform/layer2/document_extraction/application/status.py` [L2-M03-BR24–L2-M03-BR25, L2-M03-BR31, L2-M03-NFR02, L2-M03-NFR12]
- [X] T053 [A] Implement authorized sealed-root/document-page retrieval with integrity-bound cursor and no partial/ORM/content-location exposure in `src/data_platform/layer2/document_extraction/application/queries/read_extraction_page.py` [L2-M03-BR25, L2-M03-BR31, L2-M03-NFR01–L2-M03-NFR02]
- [X] T054 [A] Export M03 use cases/models without importing infrastructure adapters in `src/data_platform/layer2/document_extraction/application/__init__.py` [L2-M03-AC16]

**Application checkpoint**: T036–T054 depend only on domain and versioned public contracts/ports.
No Google/parser/SQL/broker implementation, Layer 1/M01 table access, LLM or Layer 3 writer exists.

## Phase 4 — Infrastructure and adapters

- [X] T055 [I] Add the pinned PDF/DOCX parser dependencies and typing exclusions only where needed in `pyproject.toml` [L2-M03-BR18, L2-M03-NFR04]
- [X] T056 [I] Regenerate the frozen dependency graph for `pypdf==6.21.2` and `python-docx==1.2.0` in `uv.lock` [L2-M03-BR18, L2-M03-NFR04]
- [X] T057 [I] Implement authoritative current/historical file authorization and fail-closed missing-authorizer behavior inside Layer 1 in `src/data_platform/layer1/connector_adapters/infrastructure/current_asset_authorization.py` [L2-M03-BR02–L2-M03-BR08, L2-M03-AC05–L2-M03-AC06]
- [X] T058 [I] Implement Drive v2 metadata retrieval including `modifiedTime`, mandatory MD5, current reauthorization, immutable handle digest and bounded range reads in `src/data_platform/layer1/connector_adapters/infrastructure/asset_readers.py` [L2-M03-BR03–L2-M03-BR12, L2-M03-AC05–L2-M03-AC08]
- [X] T059 [I] Implement the M03 adapter over public Layer 1 file-reader v2 with no Layer 1 internal/provider imports in `src/data_platform/layer2/document_extraction/infrastructure/layer1_reader.py` [L2-M03-BR02–L2-M03-BR08, L2-M03-AC05–L2-M03-AC06]
- [X] T060 [I] Implement `pypdf` signature/structure/encryption/page parsing, decoded-stream bound and deterministic page/block frames in `src/data_platform/layer2/document_extraction/infrastructure/parsers/pdf.py` [L2-M03-BR10–L2-M03-BR13, L2-M03-BR16, L2-M03-BR24, L2-M03-BR27]
- [X] T061 [I] Implement DOCX ZIP/OOXML entry/path/ratio/depth/XML/entity/relationship preflight and main-body paragraph/table parsing in `src/data_platform/layer2/document_extraction/infrastructure/parsers/docx.py` [L2-M03-BR10–L2-M03-BR14, L2-M03-BR24, L2-M03-BR26–L2-M03-BR28]
- [X] T062 [I] Implement strict UTF-8/BOM bounded decoder, binary-control guard and original byte/line/paragraph locations in `src/data_platform/layer2/document_extraction/infrastructure/parsers/text.py` [L2-M03-BR10–L2-M03-BR11, L2-M03-BR15–L2-M03-BR17, L2-M03-BR24, L2-M03-BR27]
- [X] T063 [I] Implement no-network/tool/shell child parser runner, bounded frames, 30-second watchdog, termination and normalized diagnostics in `src/data_platform/layer2/document_extraction/infrastructure/parsers/process_runner.py` [L2-M03-BR24, L2-M03-BR29–L2-M03-BR30, L2-M03-NFR05, L2-M03-NFR12]
- [X] T064 [I] Export only registered parser adapters behind M03 parser ports in `src/data_platform/layer2/document_extraction/infrastructure/parsers/__init__.py` [L2-M03-BR09–L2-M03-BR10, L2-M03-BR30]
- [X] T065 [I] Define SQLAlchemy metadata for tenant-bound `m03_*` command/session/raw/unit/index/checkpoint/document/root/outbox/staging entities without body/secret columns in `src/data_platform/layer2/document_extraction/infrastructure/db/models.py` [L2-M03-BR18–L2-M03-BR25, L2-M03-NFR01–L2-M03-NFR03]
- [X] T066 [I] Implement tenant-first repositories, semantic uniqueness, append-only documents, immutable receipts/checkpoints and session fence/revision CAS in `src/data_platform/layer2/document_extraction/infrastructure/db/repositories.py` [L2-M03-BR18–L2-M03-BR25, L2-M03-NFR01, L2-M03-NFR06–L2-M03-NFR07]
- [X] T067 [I] Implement atomic raw seal, unit receipt/index/checkpoint and terminal document/root/checkpoint/outbox UoW transactions in `src/data_platform/layer2/document_extraction/infrastructure/db/unit_of_work.py` [L2-M03-BR22–L2-M03-BR25, L2-M03-NFR06–L2-M03-NFR07]
- [X] T068 [P] [I] Implement sealed-document/root/page/checkpoint projections that return public values and hide unsealed units/ORM rows in `src/data_platform/layer2/document_extraction/infrastructure/db/projections.py` [L2-M03-BR25, L2-M03-BR31, L2-M03-NFR01–L2-M03-NFR02]
- [X] T069 [I] Export M03 database adapters for module-local composition only in `src/data_platform/layer2/document_extraction/infrastructure/db/__init__.py` [L2-M03-AC16]
- [X] T070 [I] Create forward revision `l2m03_0001_document_extraction` after `l2m02_0001` with only tenant-first `m03_*` constraints/indexes in `migrations/layer2/versions/l2m03_0001_document_extraction.py` [L2-M03-BR18–L2-M03-BR25, L2-M03-NFR01, L2-M03-NFR06–L2-M03-NFR07]
- [X] T071 [I] Register M03 metadata in the independent Layer 2 Alembic environment while preserving one deterministic head in `migrations/layer2/env.py` [L2-M03-AC16]
- [X] T072 [I] Implement development-only content-addressed raw spool/unit/root store with atomic append/seal/open/checksum and safe orphan deletion in `src/data_platform/layer2/document_extraction/infrastructure/content/local.py` [L2-M03-BR07, L2-M03-BR22–L2-M03-BR25, L2-M03-NFR05–L2-M03-NFR07]
- [X] T073 [I] Export content adapters behind M03 ports and reject the local adapter in production profiles in `src/data_platform/layer2/document_extraction/infrastructure/content/__init__.py` [L2-M03-BR31, L2-M03-AC16]
- [X] T074 [P] [I] Implement strict M01 command/status serialization with unknown-major and document-body/secret rejection in `src/data_platform/layer2/document_extraction/infrastructure/messaging/serialization.py` [L2-M03-BR01, L2-M03-BR31, L2-M03-NFR02–L2-M03-NFR03]
- [X] T075 [I] Implement M01 command consumer and reference-only status outbox adapters over at-least-once transport in `src/data_platform/layer2/document_extraction/infrastructure/messaging/adapters.py` [L2-M03-BR22–L2-M03-BR25, L2-M03-BR31]
- [X] T076 [I] Implement bounded outbox claim/publish/ack/abandon without body serialization in `src/data_platform/layer2/document_extraction/infrastructure/messaging/dispatcher.py` [L2-M03-BR22–L2-M03-BR25, L2-M03-NFR06]
- [X] T077 [I] Export messaging adapters without broker clients or payload-bearing public types in `src/data_platform/layer2/document_extraction/infrastructure/messaging/__init__.py` [L2-M03-NFR02, L2-M03-AC16]
- [X] T078 [P] [I] Implement immutable parser/extraction policy lookup with all planned limits and config checksum in `src/data_platform/layer2/document_extraction/infrastructure/policy_catalog.py` [L2-M03-BR09–L2-M03-BR12, L2-M03-BR24, L2-M03-BR26–L2-M03-BR28]
- [X] T079 [P] [I] Implement bounded session recovery and unreferenced-staging cleanup scanners through M03 ports in `src/data_platform/layer2/document_extraction/infrastructure/recovery.py` [L2-M03-BR20–L2-M03-BR25, L2-M03-NFR06–L2-M03-NFR07]
- [X] T080 [I] Export only M03 infrastructure entrypoints required by module-local composition in `src/data_platform/layer2/document_extraction/infrastructure/__init__.py` [L2-M03-AC16]

**Infrastructure checkpoint**: T055–T080 are complete only after Layer 1 owner tests, parser safety,
M03 persistence/content/messaging and migration tests pass. The local store remains development-only.

## Phase 5 — Worker and composition surfaces

- [X] T081 [S] Implement module-local consume/materialize/route/extract/seal/recover/outbox/cleanup worker entrypoints using application use cases only in `src/data_platform/layer2/document_extraction/workers/tasks.py` [L2-M03-BR20–L2-M03-BR25, L2-M03-NFR05–L2-M03-NFR08]
- [X] T082 [S] Define explicit M03 queue/consumer registration inert unless file-v2 and M03 capabilities are enabled in `src/data_platform/layer2/document_extraction/workers/registration.py` [L2-M03-BR05, L2-M03-NFR10]
- [X] T083 [S] Export worker registration without global side effects in `src/data_platform/layer2/document_extraction/workers/__init__.py` [L2-M03-AC16]
- [X] T084 [S] Build the M03 module composition root with file-v2, parser, checkpoint and local-versus-production content gates in `src/data_platform/layer2/document_extraction/composition.py` [L2-M03-NFR10–L2-M03-NFR11, L2-M03-AC16]
- [X] T085 [S] Extend Layer 2 composition with opt-in M03 while keeping global business runtime closed pending evidence in `src/data_platform/layer2/composition.py` [L2-M03-NFR10, L2-M03-AC16]
- [X] T086 [S] Document implemented/deferred surfaces, PDF/DOCX/TXT-only scope, parser pins, local-store limitation and closed activation gate in `src/data_platform/layer2/document_extraction/README.md` [L2-M03-BR30–L2-M03-BR31, L2-M03-NFR10–L2-M03-NFR11]

**Surface checkpoint**: module-local M03 may be constructed for tests, but no task activates it in
global production bootstrap before owner-contract, live Drive, recovery and security approval.

## Phase 6 — Verification

- [X] T087 [P] [T] Add canonical JSON and domain-separated source/raw/parser/document/locator/element/unit/root golden vectors and mutation tests in `tests/layer2/unit/document_extraction/test_identifiers.py` [L2-M03-BR16–L2-M03-BR19, L2-M03-NFR04, L2-M03-AC03–L2-M03-AC04]
- [X] T088 [P] [T] Add complete workflow/source/reference/asset/adapter/file/parser/checkpoint binding mutation matrix in `tests/layer2/unit/document_extraction/test_bindings.py` [L2-M03-BR01–L2-M03-BR08, L2-M03-BR20, L2-M03-AC05–L2-M03-AC06]
- [X] T089 [P] [T] Add PDF/DOCX/TXT locator, hierarchy, one-based/order/range and impossible-location tests in `tests/layer2/unit/document_extraction/test_citations.py` [L2-M03-BR13–L2-M03-BR17, L2-M03-AC01–L2-M03-AC02]
- [X] T090 [P] [T] Add document/element/parent/order/unit/complete-root, new-version history and no-partial visibility domain tests in `tests/layer2/unit/document_extraction/test_documents.py` [L2-M03-BR13–L2-M03-BR19, L2-M03-BR25, L2-M03-AC01–L2-M03-AC04]
- [X] T091 [P] [T] Add policy boundary, route/signature, checkpoint chain, legal/illegal session transition, fence/revision/deadline tests in `tests/layer2/unit/document_extraction/test_sessions.py` [L2-M03-BR09–L2-M03-BR12, L2-M03-BR20–L2-M03-BR28]
- [X] T092 [P] [T] Add 100-delivery command dedupe, same-ID/different-digest, wrong tenant/route and terminal receipt reuse tests in `tests/layer2/unit/document_extraction/test_consume_step.py` [L2-M03-BR01–L2-M03-BR05, L2-M03-BR22, L2-M03-NFR01, L2-M03-AC03]
- [X] T093 [P] [T] Add range retry, metadata drift/revoke, chunk checksum, zero/oversize, spool resume and raw seal application tests in `tests/layer2/unit/document_extraction/test_materialize_file.py` [L2-M03-BR03, L2-M03-BR06–L2-M03-BR12, L2-M03-BR20–L2-M03-BR24]
- [X] T094 [P] [T] Add route, parser result, timeout/crash, unit dedupe/checkpoint and partial-invisibility application tests in `tests/layer2/unit/document_extraction/test_extract_next_unit.py` [L2-M03-BR09–L2-M03-BR17, L2-M03-BR20–L2-M03-BR30]
- [X] T095 [P] [T] Add terminal checksum/count/root seal, exact reader cursor, wrong-binding and unsealed-root denial tests in `tests/layer2/unit/document_extraction/test_seal_and_read.py` [L2-M03-BR18–L2-M03-BR25, L2-M03-BR31, L2-M03-AC12–L2-M03-AC14]
- [X] T096 [P] [T] Add valid/malformed/encrypted/page-limit/decoded-amplification/order/provenance PDF adapter tests in `tests/layer2/unit/document_extraction/test_pdf_parser.py` [L2-M03-BR10–L2-M03-BR13, L2-M03-BR16, L2-M03-BR24, L2-M03-BR27, L2-M03-AC01–L2-M03-AC02]
- [X] T097 [P] [T] Add main-body paragraph/heading/table/cell and ZIP/path/ratio/XML/entity/relationship DOCX adapter tests in `tests/layer2/unit/document_extraction/test_docx_parser.py` [L2-M03-BR10–L2-M03-BR14, L2-M03-BR26–L2-M03-BR28, L2-M03-AC01–L2-M03-AC02, L2-M03-AC09]
- [X] T098 [P] [T] Add strict UTF-8/BOM, invalid encoding, NUL/binary, multiline/paragraph and exact byte citation tests in `tests/layer2/unit/document_extraction/test_text_parser.py` [L2-M03-BR10–L2-M03-BR11, L2-M03-BR15–L2-M03-BR17, L2-M03-AC01–L2-M03-AC02, L2-M03-AC11]
- [X] T099 [T] Add fresh/repeated/prior-head migration, exact `l2m03_0001`, ownership, unknown-head and preservation rollback tests in `tests/layer2/integration/document_extraction/test_migrations.py` [L2-M03-NFR07]
- [X] T100 [P] [T] Add PostgreSQL tenant uniqueness, CAS/fence, immutable receipts/checkpoints, append-only versions, atomic root/outbox and body-column exclusion tests in `tests/layer2/integration/document_extraction/test_persistence.py` [L2-M03-BR18–L2-M03-BR25, L2-M03-NFR01–L2-M03-NFR07]
- [X] T101 [P] [T] Add raw/unit/root stage/seal/reuse/checksum, complete-only reads, corrupt/missing content and bounded orphan cleanup tests in `tests/layer2/integration/document_extraction/test_content_visibility.py` [L2-M03-BR07, L2-M03-BR22–L2-M03-BR25, L2-M03-NFR05–L2-M03-NFR07]
- [X] T102 [P] [T] Add status outbox redelivery/lost-ack/retry/prohibited-body/deterministic identity tests in `tests/layer2/integration/document_extraction/test_messaging.py` [L2-M03-BR22–L2-M03-BR25, L2-M03-BR31, L2-M03-NFR02, L2-M03-NFR06]
- [X] T103 [P] [T] Add module-local dependency injection, parser/file-v2 capability, local/production store and closed-global-mount tests in `tests/layer2/integration/document_extraction/test_composition.py` [L2-M03-NFR10–L2-M03-NFR11, L2-M03-AC16]
- [X] T104 [P] [T] Add Layer 1 v2 metadata/current authorization/revoke-between-chunks/handle-drift/provider-call-count and v1 regression tests in `tests/layer1/contract/test_file_asset_reader_v2.py` [L2-M03-BR03–L2-M03-BR08, L2-M03-AC05–L2-M03-AC06]
- [X] T105 [P] [T] Add M01 retry command checkpoint/fence/effect continuity and reference-only status recovery tests in `tests/layer2/integration/processing_workflow/test_m03_checkpoint_recovery.py` [L2-M03-BR20–L2-M03-BR25, L2-M03-AC12–L2-M03-AC13]
- [X] T106 [P] [T] Extend PDF gold fixture with expected page/block citation, parser policy and raw/output checksums in `integration/layer2/fixtures/gold-v1/drive-pdf-v2.json` [L2-M03-BR13, L2-M03-BR16–L2-M03-BR18, L2-M03-AC01–L2-M03-AC03]
- [X] T107 [P] [T] Extend DOCX gold fixture with headings/tables/cells, part/order citations, parser policy and checksums in `integration/layer2/fixtures/gold-v1/drive-docx-v2.json` [L2-M03-BR14, L2-M03-BR16–L2-M03-BR18, L2-M03-AC01–L2-M03-AC03]
- [X] T108 [P] [T] Extend TXT gold fixture with BOM/multiline/byte/line/paragraph citations, policy and checksums in `integration/layer2/fixtures/gold-v1/drive-txt-v2.json` [L2-M03-BR15–L2-M03-BR18, L2-M03-AC01–L2-M03-AC03, L2-M03-AC11]
- [X] T109 [P] [T] Add bounded builders for encrypted/corrupt/empty/oversize PDF, malicious DOCX, invalid/binary TXT and prompt-injection fixtures in `tests/layer2/fixtures/document_extraction/builders.py` [L2-M03-BR11–L2-M03-BR12, L2-M03-BR26–L2-M03-BR29, L2-M03-AC08–L2-M03-AC11, L2-M03-AC15]
- [X] T110 [T] Add local M01→M03→sealed M04 PDF/DOCX/TXT scenarios, exact provenance and 100-run stability in `tests/layer2/e2e/checkpoints/test_cp_l2_01_m03_local.py` [L2-M03-AC01–L2-M03-AC07, L2-M03-AC14, L2-M03-AC16]
- [X] T111 [T] Add crash injection around range/raw seal/parser frame/unit transaction/root seal/publish/ack with zero duplicate/public partial effects in `tests/layer2/e2e/checkpoints/test_cp_l2_01_m03_recovery.py` [L2-M03-BR20–L2-M03-BR25, L2-M03-NFR06–L2-M03-NFR07, L2-M03-AC12–L2-M03-AC13]
- [X] T112 [T] Add M04 sealed-root retrieval and citation/source/parser lineage preservation boundary tests in `tests/layer2/e2e/checkpoints/test_cp_l2_02_m03_boundary.py` [L2-M03-BR31, L2-M03-AC14]
- [X] T113 [T] Add explicitly gated live Drive PDF/DOCX/TXT, multi-range, metadata-change, revoke, permission, timeout and restart acceptance in `tests/layer2/integration/document_extraction/test_drive_acceptance.py` [L2-M03-BR03–L2-M03-BR12, L2-M03-BR20–L2-M03-BR24, L2-M03-NFR08, L2-M03-NFR10]
- [X] T114 [P] [T] Add cross-organization command/read/checkpoint/status denial and non-disclosing errors in `tests/layer2/security/document_extraction/test_organization_isolation.py` [L2-M03-NFR01, L2-M03-AC05]
- [X] T115 [P] [T] Add raw/extracted body, credential/token/path canaries across SQL, content metadata, broker/status, logs, metrics, audit, errors and projections in `tests/layer2/security/document_extraction/test_payload_and_secret_exclusion.py` [L2-M03-NFR02–L2-M03-NFR03, L2-M03-NFR12, L2-M03-AC15]
- [X] T116 [P] [T] Add malicious parser process capability, prompt-injection inertness, watchdog termination and ZIP/XML/PDF amplification tests in `tests/layer2/security/document_extraction/test_malicious_files.py` [L2-M03-BR24, L2-M03-BR26–L2-M03-BR30, L2-M03-AC08–L2-M03-AC10, L2-M03-AC15]
- [X] T117 [P] [T] Add all file/range/page/entry/ratio/paragraph/cell/element/canonical-byte/time boundaries, bounded memory/disk and p99 deadline tests in `tests/layer2/performance/document_extraction/test_bounded_workload.py` [L2-M03-BR12, L2-M03-BR24, L2-M03-BR26–L2-M03-BR28, L2-M03-NFR05, L2-M03-NFR08]
- [X] T118 [P] [T] Extend architecture assertions for framework-free M03, infrastructure-only parsers/Google/SQL/broker, public-only cross-module imports, no LLM/Layer 3 and closed bootstrap in `tests/architecture/test_boundaries.py` [L2-M03-BR05, L2-M03-BR30–L2-M03-BR31, L2-M03-AC16]
- [X] T119 [T] Run every command in `specs/008-l2-m03-document-content-extraction/quickstart.md`, coverage, Ruff, mypy, contracts, architecture and `git diff --check`, recording all failures/warnings/skips/xfails without weakening gates [L2-M03-NFR08–L2-M03-NFR11]

**Verification checkpoint**: T087–T119 pass without counting skip/xfail as evidence. Repository
coverage remains at least 85%; M03 domain/application branch coverage is at least 90%. A skipped
live Drive test keeps CP-L2-01 non-PASS, and CP-L2-02 remains pending M04 correctness evidence.

## Phase 7 — Traceability and evidence

- [X] T120 [E] Replace planned targets with implemented paths, task/test IDs and actual status for every BR/NFR/AC in `specs/008-l2-m03-document-content-extraction/traceability.md` [L2-M03-BR01–L2-M03-BR31, L2-M03-NFR01–L2-M03-NFR12, L2-M03-AC01–L2-M03-AC16]
- [X] T121 [E] Record Layer 1 file-v2 compatibility, v1 regression, current authorization, Drive metadata behavior and remaining live limitations in `integration/layer1/evidence/l1-l2-google-drive-file-reader-v2-2026-10-27.md` [L2-M03-BR03–L2-M03-BR08]
- [X] T122 [E] Record M01 M03 checkpoint-redelivery compatibility without changing M01 completion claims in `integration/layer2/evidence/cp-l2-01-m01-m03-checkpoint-2026-10-27.md` [L2-M03-BR20–L2-M03-BR25]
- [X] T123 [E] Record exact commit/tree, environment, migration head, parser/policy/file/fixture checksums, Drive safe scope, commands/results, coverage, skips and remaining acceptance in `integration/layer2/evidence/cp-l2-01-m03-document-extraction-2026-10-27.md` [L2-M03-NFR08–L2-M03-NFR11]
- [X] T124 [E] Record M03→M04 sealed-root/citation lineage evidence while explicitly withholding M04 correctness and CP-L2-02 PASS in `integration/layer2/evidence/cp-l2-02-m03-boundary-2026-10-27.md` [L2-M03-AC14]
- [X] T125 [E] Update Layer 1/Layer 2 contract maturity only to the level proven by owner/consumer/live evidence in `integration/layer1/contract-registry.md` and `integration/layer2/contract-registry.md` [L2-M03-NFR10–L2-M03-NFR11]
- [X] T126 [E] Add M03 requirement/test/evidence links and preserve extraction-versus-normalization/semantic ownership in `integration/layer2/traceability.md` [L2-M03-BR30–L2-M03-BR31, L2-M03-AC14, L2-M03-AC16]
- [X] T127 [E] Update M01→M03→M04 and downstream citation-lineage dependency edges in `integration/layer2/dependency-graph.md` [L2-M03-BR05, L2-M03-BR31, L2-M03-AC14, L2-M03-AC16]
- [X] T128 [E] Update CP-L2-01 only from T121–T123 evidence and keep CP-L2-02 pending unless separately proven by M04 evidence in `integration/layer2/checkpoints.md` [L2-M03-NFR10–L2-M03-NFR11]
- [X] T129 [E] Reconcile implemented/deferred parser, live Drive, production content-store, activation and rollback details in `specs/008-l2-m03-document-content-extraction/quickstart.md` [L2-M03-NFR10]

**Evidence checkpoint**: evidence is last. CP-L2-01 may become PASS only when owner-contract,
PostgreSQL, transport, live Drive exact-scope/revocation, recovery, parser safety and security all
pass. Local fixtures/local content/M04 protocol tests never prove production storage, M04
normalization, M06 semantics or CP-L2-02 completion.

## Dependencies

- **Contract gate**: T001 → T002–T008; T002–T008 → T009–T017; T009–T017 → T018–T022.
- **Domain gate**: T001–T022 → T023–T026; T023–T026 → T027–T035.
- **Application/ports gate**: T023–T035 → T036–T045; T036–T045 → T046–T054.
- **Infrastructure gate**: T001–T008/T036–T054 → T055–T064; T038–T054 → T065–T080;
  T065 → T066–T071; T039 → T072–T073; T040 → T074–T077.
- **Surface gate**: T055–T080 → T081–T086; no task authorizes global production activation.
- **Verification gate**: T009–T086 → T087–T098; T070–T071 → T099; T065–T080 → T100–T104;
  T081–T086 → T103; T087–T104 → T105–T118; T087–T118 → T119.
- **Evidence gate**: T119 → T120–T127; T121–T127 → T128; T128 → T129. Failed/skipped live
  evidence cannot be overridden by documentation.

## Parallel opportunities

- After T001, Layer 1 v2 contract/schema/example tasks T002–T006 and M01 fixtures T007–T008 touch
  separate owner artifacts and may proceed in parallel subject to owner review.
- After owner contracts, M03 public contract files T009–T013 can proceed in parallel before
  registry/exports/verifier/tests T014–T022.
- Domain tasks T024–T026 and T029–T033 touch separate invariant files after canonicalization is
  stable; document/citation tasks T027–T028 then converge on those values.
- Ports T037–T042 and application authorization T045 may proceed in parallel after the domain gate.
- PDF, DOCX and TXT adapters T060–T062 are parallel after parser ports/policy; DB projections,
  content, serializer, policy and recovery adapters touch separate files after their ports.
- Unit suites T087–T098, fixture tasks T106–T109, security T114–T116, performance T117 and
  architecture T118 are parallel after their implementation prerequisites.
- Evidence T120–T127 may be drafted in parallel after T119; checkpoint status T128 waits for all.

## Requirement coverage audit

| Requirement set | Implementation tasks | Verification/evidence tasks |
| --- | --- | --- |
| L2-M03-BR01–BR08 | T001–T009, T025, T031, T036, T044–T047, T057–T059 | T018–T020, T088, T092–T095, T104–T105, T110–T115, T120–T128 |
| L2-M03-BR09–BR17 | T010–T014, T026–T028, T032–T033, T037, T044, T048–T049, T060–T064, T078 | T018, T089–T098, T106–T117, T120–T129 |
| L2-M03-BR18–BR25 | T009–T013, T023–T031, T038–T054, T065–T080, T081 | T018–T021, T087–T105, T110–T117, T120–T129 |
| L2-M03-BR26–BR31 | T014, T026, T032–T033, T037–T043, T048–T053, T060–T064, T072–T086 | T018–T021, T096–T119, T120–T129 |
| L2-M03-NFR01–NFR04 | T002–T017, T023–T025, T038–T045, T052–T053, T055–T077 | T018–T021, T087–T105, T110–T116, T118–T129 |
| L2-M03-NFR05–NFR08 | T026, T029–T033, T037–T051, T063–T080, T081 | T091–T103, T105–T119, T120–T129 |
| L2-M03-NFR09–NFR12 | T001–T022, T033, T042, T052, T063, T078–T086 | T018–T022, T102–T119, T120–T129 |
| L2-M03-AC01–AC04 | T010–T013, T023–T032, T048–T050, T060–T068 | T018, T087–T098, T106–T112, T120–T129 |
| L2-M03-AC05–AC08 | T001–T009, T025–T026, T031–T033, T036, T046–T048, T057–T064 | T019–T020, T088, T091–T109, T110–T117, T120–T129 |
| L2-M03-AC09–AC13 | T026–T033, T037–T052, T060–T079, T081 | T091–T105, T109–T117, T120–T129 |
| L2-M03-AC14–AC16 | T013–T016, T034–T045, T050–T054, T068–T086 | T018–T022, T095, T103, T110–T119, T120–T129 |

## Done when

- [X] Every task has a unique ID, architecture label, concrete action and exact repository path.
- [X] Layer 1 owner convergence precedes M03 consumers; domain precedes use cases; ports precede
      adapters; migrations precede persistence integration; evidence is last.
- [X] Every `L2-M03-BRxx`, `L2-M03-NFRxx` and `L2-M03-ACxx` maps to implementation,
      verification and evidence tasks.
- [X] No skipped/xfail, DRAFT contract, local fixture/store or synthetic provider is represented
      as live Drive, production storage, M04/M06 correctness or checkpoint completion.
- [X] No task adds excluded formats/providers, OCR/image extraction, LLM/business semantics,
      internal imports, cross-module table access, Layer 3 writes or premature global activation.
