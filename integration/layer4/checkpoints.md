# Layer 4 Integration Checkpoints

| Gate | State | Entry criteria | Evidence |
|---|---|---|---|
| CP00 | ACCEPTED_LOCAL | owner decisions; schema/runtime/example/OpenAPI checks | `evidence/CP00/README.md` |
| CP01 | LOCAL_CANDIDATE_PASS; INTEGRATION_BLOCKED | fake-boundary orchestration, security and architecture suites passed; real authorities remain unavailable | `evidence/CP01/README.md` |
| CP02 | BLOCKED_UPSTREAM | real structured+lineage producer/consumer and REST journey | `evidence/CP02/README.md` |
| CP06 | BLOCKED_UPSTREAM | real audit/quota targets, recovery, transport parity and approved load | `evidence/CP06/README.md` |

CP00 decision approver: Huy, 2026-11-23. CP01 evidence was observed on the same date against a
dirty implementation candidate and expires when a public contract, policy authority, snapshot
authority, or lifecycle order changes. A skipped, mocked, quarantined, or blocked integration test
cannot promote CP02/CP06.
