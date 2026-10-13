# Quickstart Validation — L1-M03

This guide applies after L1-M03 tasks are implemented. It proves the planned module and PostgreSQL CP03 path; it does not make the current DRAFT contracts, global composition, or checkpoint pass merely by existing.

## Prerequisites

- Python 3.12.11 and uv 0.12.7 from the repository baseline.
- Docker-compatible runtime for the repository PostgreSQL/Redis profile.
- Reviewed M03 contract candidates and converged M01/M02 consumer fixtures.
- Test-only PostgreSQL metadata role with no business-table `SELECT`, plus canary secret references.
- No production credential, source, volume, or environment.

## 1. Static, architecture, and contract gate

```powershell
uv sync --frozen
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run python scripts/check_architecture.py
uv run python scripts/verify_contracts.py
uv run pytest tests/layer1/contract/validation_discovery tests/layer1/architecture/test_validation_discovery_boundaries.py
```

Expected: all M03 schemas/examples/OpenAPI resolve; C05 producer fixtures pass; v1/v2 compatibility rules are explicit; domain imports no framework/provider SDK; no M01/M02 internal or repository type crosses into M03.

## 2. Domain and property gate

```powershell
uv run pytest tests/layer1/unit/validation_discovery --cov=data_platform.layer1.validation_discovery --cov-branch --cov-fail-under=90
```

Expected coverage includes run terminality, seven-step short-circuit, retry/deadline, partial/resume snapshots, 100 ordering permutations, Unicode/number/time canonicalization, duplicate identity, all five change classifications, publish gates, reference transitions, retention, and evidence truncation.

## 3. Migration and PostgreSQL integration gate

Start the isolated test services with the repository’s documented compose profile, then run:

```powershell
uv run alembic -c alembic-layer1.ini upgrade head
uv run pytest tests/layer1/integration/validation_discovery -m integration
```

Expected:

1. Fresh and M01-head upgrades create only `m03_*` additions.
2. Two workers claiming the same run produce one owner.
3. Duplicate pages are no-ops; changed-content replay fails.
4. Every injected publish-participant failure rolls back M01 and M03 effects.
5. A lost response replays one receipt/manifest/reference/event set.
6. Inbox/outbox redelivery creates one business effect.
7. Expiry/cleanup/restore preserve manifests and provenance.

Do not run a destructive downgrade against a non-disposable database.

## 4. Security gate

```powershell
uv run pytest tests/layer1/security/validation_discovery -m security
uv run detect-secrets scan --all-files
```

Expected: organization/role/audience denials do not reveal existence; TLS and egress fail closed; credential is not used before verified TLS; forbidden provider operations are absent; canary tokens occur zero times in DB dumps, logs, traces, audit, outbox, errors, manifests, references, API responses, and evidence files.

## 5. Performance and resource gate

```powershell
uv run pytest tests/layer1/performance/validation_discovery
```

Expected in the documented reference environment:

- healthy validation p95 ≤20 seconds;
- discovery ≤60 seconds for each stated reference volume;
- page ≤1,000 and bounded streaming memory;
- evidence ≤32 KiB with truthful truncation;
- API payload ≤1 MiB;
- exactly 10 MiB inline boundary behavior and immutable artefact/checksum behavior above it;
- telemetry labels exclude display names and unbounded native values.

## 6. CP03 PostgreSQL golden path

```powershell
uv run pytest tests/layer1/e2e/checkpoints/test_cp03_postgresql_layer1.py -m e2e --no-cov
```

The journey must:

1. create a source/config through M01 with an exact PostgreSQL adapter pin;
2. validate seven ordered steps without reading a business row;
3. discover only scoped technical metadata through M02;
4. canonicalize, fingerprint, and classify deterministically;
5. publish config/manifest/reference/audit/outbox in one transaction;
6. resolve the reference through a Layer 2 stub without returning secret material from M03;
7. replace the config and prove old-reference 410/new-reference active behavior;
8. redeliver an event and prove one consumer effect.

Expected evidence is recorded under `integration/layer1/evidence/` and linked from [traceability.md](traceability.md). Update `integration/layer1/checkpoints.md` to PASS only after every required gate is actually green and explicitly approved.

## 7. Activation gate

After approval, run the repository’s full quality suite and verify the composition diff separately. `LAYER1_IMPLEMENTED` must remain `False` if any contract, migration, security, performance, recovery, or CP03 item is missing, skipped, xfailed, or represented only by a fake.
