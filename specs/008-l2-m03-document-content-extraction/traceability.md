# Traceability — L2-M03 Document Content Extraction

This trace maps requirements to the implementation and verification state observed on 2026-10-27.
The summary tables below retain the design grouping; the authoritative per-ID implementation matrix
at the end records concrete paths, task/test IDs and actual status. `PASS LOCAL` is not live-provider,
production-content-store, CP-L2-01 or CP-L2-02 approval.

## Business rules

| Requirements | Implemented ownership summary | Primary verification | Gate |
| --- | --- | --- | --- |
| BR01–BR05 | command consumer, authorization, Layer 1 v2 port | command/binding/capability/architecture contract tests | Contract / CP-L2-01 |
| BR06–BR08 | Layer 1 v2 adapter, raw receipt/materializer | immutable metadata mutation, changed-file and SHA-256 tests | Owner contract / Adapter |
| BR09–BR11 | parser registry/signature routing | MIME/signature/extension/unsupported matrix | Domain / Security |
| BR12, BR26–BR28 | extraction policy, parser preflight/watchdog | file/page/ZIP/XML/entry/ratio/decoded-stream boundary tests | Security / Performance |
| BR13–BR17 | parser adapters, citation/canonicalization domain | PDF/DOCX/TXT golden order and locator vectors | Domain / CP-L2-01 |
| BR18–BR19 | identifiers, document repository | 100-run checksum and append-only new-version tests | Domain / Persistence |
| BR20–BR25 | session/checkpoint/UoW/content visibility | foreign/stale checkpoint, crash/timeout/redelivery matrix | Persistence / Recovery |
| BR29–BR31 | parser process, status/public reader, architecture | prompt-injection inertness, body exclusion, no-LLM/Layer3 tests | Security / Architecture |

## Acceptance criteria

| Acceptance | Implemented evidence summary |
| --- | --- |
| AC01–AC02 | per-format golden documents with exact ordered elements and structured locators |
| AC03 | 100 command/extraction redeliveries produce one semantic root and identical checksums |
| AC04 | provider v2 fixture creates distinct append-only document version/history |
| AC05–AC07 | binding/capability/current-state and MIME/signature mutation matrix before byte/parser access |
| AC08–AC11 | empty/encrypted/corrupt/unsupported/ZIP/XML/limit/encoding malicious corpus |
| AC12–AC13 | fault injection at all stage/transaction/ack points and parser timeout recovery |
| AC14 | M04 consumer traverses artifact → document → element/citation → raw/source/parser provenance |
| AC15 | inert prompt/tool text plus logs/status/SQL/broker/audit canaries |
| AC16 | import graph, no LLM client, no business semantic fields, no Layer 3 writes |

## Non-functional requirements

| Requirements | Implemented evidence summary |
| --- | --- |
| NFR01 | tenant-first keys and cross-tenant command/read/checkpoint/status denial |
| NFR02–NFR03, NFR12 | payload/credential canaries and normalized safe error snapshots |
| NFR04 | canonical golden vectors and parser-policy compatibility diff |
| NFR05 | resource boundary and child-process watchdog measurements |
| NFR06–NFR07 | redelivery/crash/CAS/fence/atomic receipt-checkpoint tests |
| NFR08 | agreed corpus latency result: at least 99% inside M01 deadline |
| NFR09 | audit/evidence field contract checks |
| NFR10 | fake-reader/parser domain/application suite plus separately gated live Drive |
| NFR11 | schema/Pydantic parity and producer-consumer drift registry |

## Checkpoint evidence

| Checkpoint | M03 contribution | Non-claim |
| --- | --- | --- |
| CP-L2-00 | consume established bridge and new Layer 1 file v2 owner contract | does not re-promote Layer 1/live Drive |
| CP-L2-01 | M01 dispatch → M03 verified extraction → reference-only success/recovery | local fixtures do not equal live Drive or production readiness |
| CP-L2-02 | M04 reads only sealed M03 root and preserves citation/provenance | does not prove M04 normalization correctness or mark PASS alone |

Every evidence report must include commit/tree state, environment, exact dependency/parser/policy/
fixture versions and checksums, commands/results, warnings/skips and remaining external acceptance.

## Implemented per-ID matrix

| ID | Concrete owner path(s) | Task/test evidence | Actual status |
| --- | --- | --- | --- |
| L2-M03-BR01 | `application/commands/consume_step.py` | T020, T046, T092 | PASS LOCAL |
| L2-M03-BR02 | `domain/bindings.py`; `ports/file_reader.py` | T019, T025, T088 | PASS LOCAL |
| L2-M03-BR03 | Layer 1 v2 authorization; `materialize_file.py` | T057–T059, T093, T104 | PASS LOCAL; LIVE DRIVE PENDING |
| L2-M03-BR04 | `consume_step.py` | T007, T020, T046, T088 | PASS LOCAL |
| L2-M03-BR05 | `layer1/contracts/v2`; architecture rules | T002–T004, T036, T118 | PASS LOCAL |
| L2-M03-BR06 | v2 descriptor/handle; raw attestation | T002, T058–T059, T093, T104 | PASS LOCAL; LIVE DRIVE PENDING |
| L2-M03-BR07 | `domain/raw_files.py`; `content/local.py` | T024, T031, T047, T072 | PASS LOCAL |
| L2-M03-BR08 | current authorization and drift guards | T057–T059, T093, T104 | PASS LOCAL; LIVE DRIVE PENDING |
| L2-M03-BR09 | `domain/policy.py`; `route_file.py` | T014, T026, T048, T078 | PASS LOCAL |
| L2-M03-BR10 | route plus PDF/DOCX/TXT adapters | T048, T060–T062, T094 | PASS LOCAL |
| L2-M03-BR11 | parser/signature/encoding errors | T033, T060–T062, T096–T098 | PASS LOCAL |
| L2-M03-BR12 | immutable bounds policy | T026, T047, T091, T117 | PASS LOCAL |
| L2-M03-BR13 | PDF parser/citations | T027–T028, T060, T096, T106 | PASS LOCAL |
| L2-M03-BR14 | DOCX parser/citations | T027–T028, T061, T097, T107 | PASS LOCAL |
| L2-M03-BR15 | TXT parser/citations | T027–T028, T062, T098, T108 | PASS LOCAL |
| L2-M03-BR16 | `canonicalization.py`; document order | T023, T027–T028, T087, T089–T090 | PASS LOCAL |
| L2-M03-BR17 | identifier and locator domains | T010, T024, T027, T087, T089 | PASS LOCAL |
| L2-M03-BR18 | document/parser/output checksums | T009, T011, T024, T087, T110 | PASS LOCAL |
| L2-M03-BR19 | append-only document repository | T028, T066, T090, T100 | PASS LOCAL; LIVE POSTGRES PENDING |
| L2-M03-BR20 | checkpoint bindings/chains | T012, T025, T029, T088, T105 | PASS LOCAL |
| L2-M03-BR21 | format-specific unit checkpoints | T029, T049, T094, T111 | PASS LOCAL |
| L2-M03-BR22 | command/unit/document dedupe | T046–T051, T066–T067, T092, T111 | PASS LOCAL; LIVE POSTGRES PENDING |
| L2-M03-BR23 | receipt/checkpoint transaction ordering | T050–T051, T067, T095, T111 | PASS LOCAL; LIVE POSTGRES PENDING |
| L2-M03-BR24 | parser deadline/timeout handling | T029–T033, T049, T063, T094, T111 | PASS LOCAL |
| L2-M03-BR25 | complete-only reader/projections | T011–T013, T050–T053, T068, T095 | PASS LOCAL |
| L2-M03-BR26 | DOCX decompression limits | T026, T061, T097, T116–T117 | PASS LOCAL |
| L2-M03-BR27 | structural count/byte limits | T026, T060–T062, T096–T098, T117 | PASS LOCAL |
| L2-M03-BR28 | DOCX XML/entity/relationship safety | T026, T061, T097, T116 | PASS LOCAL |
| L2-M03-BR29 | inert prompt-like text | T032, T063, T109, T116 | PASS LOCAL |
| L2-M03-BR30 | structural facts only; no LLM | T011, T032, T086, T118 | PASS LOCAL |
| L2-M03-BR31 | immutable reference-only boundary | T013, T040, T050, T053, T074–T077, T112 | PASS LOCAL; M04 OWNER PENDING |
| L2-M03-NFR01 | tenant authorization/repositories | T038, T045, T065–T068, T114 | PASS LOCAL; LIVE POSTGRES PENDING |
| L2-M03-NFR02 | body-free operational surfaces | T035, T040, T042, T052, T074–T077, T115 | PASS LOCAL |
| L2-M03-NFR03 | Layer 1-only credentials | T003, T042, T065, T074, T115 | PASS LOCAL |
| L2-M03-NFR04 | canonical checksums/parser pins | T023–T024, T055–T056, T087 | PASS LOCAL |
| L2-M03-NFR05 | resource bounds/watchdog | T026, T041, T063, T072, T117 | PASS LOCAL |
| L2-M03-NFR06 | idempotency/outbox recovery | T030, T038, T051, T066–T067, T076, T111 | PASS LOCAL; LIVE POSTGRES/TRANSPORT PENDING |
| L2-M03-NFR07 | CAS/fence/atomic recovery | T030, T038, T051, T066–T067, T070, T111 | PASS LOCAL; LIVE POSTGRES PENDING |
| L2-M03-NFR08 | bounded performance/deadline corpus | T081, T113, T117, T119 | PASS SYNTHETIC; LIVE DRIVE PENDING |
| L2-M03-NFR09 | redacted provenance evidence | T035, T042, T115 | PASS LOCAL |
| L2-M03-NFR10 | deterministic suite and gated live suite | T082, T084–T086, T103, T113, T119 | PASS LOCAL; LIVE DRIVE PENDING |
| L2-M03-NFR11 | contract/schema drift verifier | T005–T006, T017–T022, T103, T119 | PASS LOCAL |
| L2-M03-NFR12 | normalized safe errors | T014, T033, T052, T063, T115 | PASS LOCAL |
| L2-M03-AC01 | three-format complete golden extraction | T089–T090, T096–T098, T106–T110 | PASS LOCAL |
| L2-M03-AC02 | stable structured locators | T010, T089, T096–T098, T106–T108 | PASS LOCAL |
| L2-M03-AC03 | 100-run stable root/checksums | T087, T092, T106–T110 | PASS LOCAL |
| L2-M03-AC04 | append-only new file version | T087, T090, T110 | PASS LOCAL |
| L2-M03-AC05 | binding/capability/current denial | T019, T088, T104, T114 | PASS LOCAL |
| L2-M03-AC06 | immutable metadata mismatch failure | T019, T088, T093, T104 | PASS LOCAL; LIVE DRIVE PENDING |
| L2-M03-AC07 | MIME/signature deterministic route | T048, T091, T094, T110 | PASS LOCAL |
| L2-M03-AC08 | empty/encrypted/corrupt/oversize/unsupported | T033, T096, T109, T116 | PASS LOCAL |
| L2-M03-AC09 | malicious DOCX matrix | T061, T097, T109, T116–T117 | PASS LOCAL |
| L2-M03-AC10 | page/paragraph/cell ceilings | T096–T097, T109, T116–T117 | PASS LOCAL |
| L2-M03-AC11 | TXT encoding and byte citations | T062, T098, T108–T109 | PASS LOCAL |
| L2-M03-AC12 | crash injection/no public partial | T095, T105, T111 | PASS LOCAL |
| L2-M03-AC13 | timeout/mid-file resume | T093–T095, T105, T111 | PASS LOCAL |
| L2-M03-AC14 | sealed M04 reader lineage boundary | T021, T095, T112, T124 | PASS M03 BOUNDARY ONLY; CP-L2-02 PENDING |
| L2-M03-AC15 | prompt injection inert; no body logs | T109, T115–T116 | PASS LOCAL |
| L2-M03-AC16 | boundaries/no LLM/no Layer 3 write | T003, T015–T016, T034, T043, T054, T069, T080, T083–T085, T118 | PASS LOCAL; GLOBAL ACTIVATION CLOSED |
