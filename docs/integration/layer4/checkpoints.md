# Layer 4 Integration Checkpoints

> **Historical record of formal status, as of the dates written below** (noted 2026-11-26). A `DRAFT`,
> `BLOCKED` or `PENDING` entry means that formal evidence was not produced, not that the code is missing.
> Current behaviour: [system-overview](../../architecture/system-overview.md). Links to `evidence/`
> folders refer to files removed on 2026-11-24 (read them from git history, commit `aaefcdba`).

| Gate | State | Entry criteria | Evidence |
|---|---|---|---|
| CP00 | ACCEPTED_LOCAL | owner decisions; schema/runtime/example/OpenAPI checks | `evidence/CP00/README.md` |
| CP01 | LOCAL_CANDIDATE_PASS; INTEGRATION_BLOCKED | fake-boundary orchestration, security and architecture suites passed; real authorities remain unavailable | `evidence/CP01/README.md` |
| CP02 | REAL_SERVICE_LANE_PASS; REST_PENDING | real structured+lineage producer/consumer and REST journey | `evidence/CP02/l4-structured-lineage-real-lane-2026-11-23.md`; `evidence/CP02/l4-question-routing-2026-11-23.md` (step 6: free text + identity lookup, real lane PASS after `l3m01_0003` + backfill) |
| CP03 | REAL_SERVICE_LANE_PASS; HYDRATED; REST_PENDING | real lexical/dense query preparation over L3-M02 (step 4) | `evidence/CP03/l4-semantic-real-lane-2026-11-23.md` |
| CP04 | REAL_SERVICE_LANE_PASS (ANSWERED with edge evidence); REST_PENDING | real graph lane over L3-M03 with `current_token = manifest_checksum` (step 5) | `evidence/CP04/l4-graph-real-lane-2026-11-23.md` |
| CP06 | BLOCKED_UPSTREAM | real audit/quota targets, recovery, transport parity and approved load | `evidence/CP06/README.md` |

CP00 decision approver: Huy, 2026-11-23. CP01 evidence was observed on the same date against a
dirty implementation candidate and expires when a public contract, policy authority, snapshot
authority, or lifecycle order changes. A skipped, mocked, quarantined, or blocked integration test
cannot promote CP02/CP06.
