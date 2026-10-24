# Layer 1 final release-gate evidence — 2026-10-24

Official status: **LAYER1_PENDING_COMPLETION**. CP03-v2 is **NOT PASS**.

Evidence is based on commit `f962ccbb6591605e4e34ecf7145a4ed6473febc7` plus the uncommitted
working-tree changes listed by `git status`. No commit, push, tag or release was created.

## Implemented release-candidate behavior

- Dashboard composes organization-scoped connector/source/run/asset/approval/activity metrics and
  reports missing broker/worker health as `UNAVAILABLE`/degraded rather than zero.
- Source detail reads durable sanitized config versions, run history, connector-aware assets,
  candidate/review, manifest/handoff and audit data. GET/refresh/polling does not create commands.
- Run cancel/retry and candidate actions are driven by backend `allowed_actions`; terminal polling
  stops.
- Drive normalization preserves drive/root → folder → file, provider identity, UTC/nullability,
  deterministic ordering/checksum and MIME policy v1. MongoDB remains database → collection →
  index with no document reads.
- Publication creates an immutable manifest, expiring read reference, outbox event, command receipt
  and audit event in one durable transaction boundary.

## Sanitized candidate example

```json
{
  "candidate_id": "00000000-0000-0000-0000-000000000101",
  "source_id": "00000000-0000-0000-0000-000000000201",
  "config_version_id": "00000000-0000-0000-0000-000000000301",
  "discovery_run_id": "00000000-0000-0000-0000-000000000401",
  "state": "APPROVED",
  "change_type": "INITIAL",
  "checksum": "sha256:<redacted-example>",
  "policy_version": "google-drive-mime-v1",
  "decision_version": 2,
  "provenance": {
    "provider": "google-drive",
    "binding": "immutable source/config/discovery-run",
    "content_read": false
  },
  "assets": [
    {
      "kind": "FILE",
      "identity": "gdrive://drive-example/file-example",
      "mime_type": "application/pdf",
      "eligibility_state": "ELIGIBLE",
      "eligibility_reason": "MIME_ALLOWED_FOR_LAYER2_HANDOFF",
      "fact_origin": "DISCOVERED"
    }
  ]
}
```

No credential, provider content, filename from a live tenant or access URL is included.

## Automated gates

| Gate | Result |
| --- | --- |
| `uv sync --frozen --check` | PASS — 87 packages, no changes |
| migration head check | PASS — `f000_0001`, `l1m03_0002` |
| Ruff format / lint | PASS — 630 files / no violations |
| mypy strict | PASS — 469 source files |
| architecture / contract registry | PASS — zero violations / contract verification passed |
| backend full suite | PASS — 461 tests; branch coverage **85.10%** |
| explicit security marker | PASS — 12 tests |
| frontend typecheck / lint | PASS |
| frontend unit/component | PASS — 10 files, 22 tests |
| accessibility | PASS — 1 test; browser route scan has no serious/critical violations |
| generated API drift | PASS |
| production build | PASS; non-blocking bundle-size warning |
| browser E2E | PASS — desktop + narrow, 82 management requests, 20 screenshots |

The repository's official `scripts/dev.py quality` command also passes end to end and now runs the
complete 461-test suite, rather than a subset that could not satisfy the repository coverage gate.

The browser run is deterministic local evidence with synthetic provider clients, not live-provider
acceptance. `detect-secrets` completed on tracked files. Reported candidates are existing generated
hashes, canary/test literals and secret-handling keywords; the added-line pattern scan found no
private key, live token, embedded credential URI or API key. The baseline was not expanded and no
credential was committed. The matching repository-history commit contains only explicit
`BROWSER-SYNTHETIC`, `PRIVATE-TEST`, `TEST` and `SYNTHETIC` fixtures plus validation/redaction code.

## CP-L1-A…F decision

| Checkpoint | Environment / command / evidence | Status | Reason and residual risk |
| --- | --- | --- | --- |
| CP-L1-A MongoDB regression | Windows local; full pytest + browser E2E; Mongo technical tree tests; prior live validation | PENDING_EXTERNAL | Automated regression and owner-run Atlas validation pass; live discovery/tree persistence after restart is missing |
| CP-L1-B Drive onboarding | Windows local; component + browser E2E; Drive screenshots | PENDING_EXTERNAL | Wizard and encrypted reference behavior pass synthetically; owner Service Account evidence missing |
| CP-L1-C Drive validation/discovery | Windows local; adapter/runtime/policy tests + browser E2E | PENDING_EXTERNAL | Metadata-only contract passes; live nested/paginated Drive run and provider audit missing |
| CP-L1-D review/publication | Windows local; gateway/runtime release-path tests | PENDING_EXTERNAL | Durable automated path passes; live Drive review/publish receipt missing |
| CP-L1-E Layer 2 handoff | Windows local; publication/handoff/security tests | PENDING_EXTERNAL | Sanitized reference contract passes; live published manifest/handoff proof missing |
| CP-L1-F recovery/release | Windows local; full suite, migration, restart/redelivery/cancel tests | PENDING_EXTERNAL | Automated gates pass; live worker restart, DB/Redis outage, backup/restore and reconnect rehearsal missing |

## Remaining blockers

1. Execute both live journeys with project-owner credentials using
   `docs/runbooks/layer1-live-acceptance.md`.
2. Capture live restart, failure-injection and artefact backup/restore evidence.
3. Review/sign CP-L1-A…F against the exact candidate commit, then decide production Drive
   activation. Until then the default activation flag remains off.

