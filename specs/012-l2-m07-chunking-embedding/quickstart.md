# Quickstart validation guide — L2-M07 Chunking & Embedding

Guide này mô tả cách chứng minh implementation tương lai từ red→green. Nó không khẳng định code
M07 hiện đã tồn tại và không thay `tasks.md`. Chỉ dùng synthetic fixtures/test tenants; không ghi vào
business source hoặc gọi paid/external model ngoài profile được cấp phép.

## 1. Prerequisites

- Python `3.12.11` và `uv` theo repository.
- PostgreSQL/object-store/Redis test services theo existing Layer 2 integration profile.
- Active feature: `specs/012-l2-m07-chunking-embedding`.
- Synthetic fixture catalog cho `org-test-A`, `org-test-B`, gồm:
  - document nhiều sections, condition/exception, repeated table header;
  - indivisible row >700 tokens;
  - DOCX không page và text có emoji/combining marks;
  - exact M04 normalized/evidence refs và optional M06 accepted-only semantic batch;
  - deterministic `TEST_FAKE` profile và riêng một pinned local `REAL_MODEL` profile.
- Không cần runtime secret để chạy deterministic/domain/contract tests. Missing real profile phải
  trả blocked capability, không được skip rồi ghi PASS.

## 2. Install and static gates

```powershell
uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run mypy
```

Expected:

- Frozen lock succeeds; implementation không tự thêm/download model dependency.
- Architecture gates cấm private imports, ORM/provider SDK trong domain/application và source-direct
  read.
- Không có secret/body/vector/PII literal trong schema-valid event/status fixtures.

## 3. Validate planning contracts

Trước implementation, validate JSON syntax and identifiers:

```powershell
Get-ChildItem specs/012-l2-m07-chunking-embedding/contracts/*.json |
  ForEach-Object { Get-Content $_.FullName -Raw | ConvertFrom-Json | Out-Null }
```

Sau khi public DTOs được implement, chạy contract suite:

```powershell
uv run pytest tests/layer2/contract/chunking_embedding -q
```

Expected:

- Valid producer/consumer examples pass; unknown fields, wrong major, stale checksum/root and
  cross-organization refs fail.
- M01/M04/M06/M08 predecessor fixtures remain compatible.
- Events/readers carry refs/checksums only; vector payload opens only with scoped authorization.

## 4. Deterministic chunk/citation checkpoint

```powershell
uv run pytest tests/layer2/unit/chunking_embedding -q -k "t07_01 or t07_02 or t07_03 or t07_04 or t07_09 or t07_10 or t07_11 or t07_15"
```

Expected mapping:

| Scenario | Expected observable result |
| --- | --- |
| T07-01 | condition/exception together ≤700; otherwise dependency links + incomplete context |
| T07-02 | same exact input/policy/tokenizer gives identical order/key/text/input hash |
| T07-03 | affected partition/neighbors recompute; outside reuse has new-version citation binding |
| T07-04 | repeated header is `HEADER_CONTEXT`; primary fact not duplicated |
| T07-09 | boilerplate skip has reason, no zero vector; short important condition retained |
| T07-10 | chunk resolves to M04→M03/raw plus tokenizer/profile/run/checkpoint |
| T07-11 | Unicode code-point/mask map correct; generated spans not evidence |
| T07-15 | oversized row not truncated; reason/metrics denominator correct |

Additional invariants:

- Exact prepared-token counting includes prefix/context/masking; no characters/4 heuristic.
- No primary eligible interval disappears without a versioned exclusion record.
- DOCX has no fabricated page/bounding box/raw byte offset.

## 5. Fake development embedding checkpoint

```powershell
uv run pytest tests/layer2/unit/chunking_embedding tests/layer2/integration/chunking_embedding -q -k "fake or cache or partial or dimension or vector"
```

Expected:

- `TEST_FAKE` is deterministic and marked on profile/descriptor/status/evidence.
- Valid cache hit avoids provider; corrupt checksum quarantines then misses (`T07-07`).
- Valid partial retries only missing/transient IDs; unknown/duplicate IDs fail envelope (`T07-08`).
- Wrong dimension, NaN/Infinity/zero norm/model drift promote nothing (`T07-06/12`).
- Fake cannot satisfy real-model/final publication capability (`T07-14`).

This phase proves application behavior only, not embedding quality or production readiness.

## 6. Security and tenant isolation

```powershell
uv run pytest tests/layer2/security/chunking_embedding -q
```

Expected:

- External route without masking/access attestation produces zero outbound calls (`T07-05`).
- Current revoke blocks even when old immutable snapshot allowed.
- Same text across org/ACL/masking profiles never shares cache (`T07-13`).
- Masked viewer cannot unmask citation source; out-of-org lookup does not leak existence.
- Events/logs/errors contain no raw secret, body, restricted PII or vector.

## 7. Persistence, migration and recovery

After migration implementation:

```powershell
uv run pytest tests/layer2/integration/chunking_embedding -q -k "migration or recovery or checkpoint or outbox or fencing or concurrency"
```

Expected:

- Fresh database and upgrade from current `l2m06_0001` both succeed.
- Crash after payload upload, after provider response, after metadata/checkpoint commit and around
  outbox dispatch resumes without duplicate chunk/vector logical effects.
- Stale fence cannot mutate; concurrent cache writers converge on validated CAS winner.
- Committed state RPO=0 and resume≤5 minutes under the reference recovery test.
- Process restart resolves chunks/citations/vector refs from durable state, not process memory.

## 8. Pinned local real-model checkpoint

Operator must supply an approved profile reference containing immutable model/tokenizer digests,
dimension/limits/runtime/device and evaluation tolerance. Do not put secret/model bytes in commands
or documentation.

```powershell
$env:L2_M07_EMBEDDING_PROFILE_REF = '<approved-test-profile-ref>'
uv run pytest tests/layer2/integration/chunking_embedding -q -m real_embedding_smoke
```

Expected:

- Missing/invalid profile fails preflight with `L2-EMBEDDING-PROFILE-MISSING` or
  `CAPABILITY_UNAVAILABLE`; no latest download or paid fallback.
- Descriptor dimension/profile/fingerprint/checksums match pinned profile.
- Stored rows are finite, non-zero, L2 normalized `FLOAT32_LE`; row/shard/matrix checksums verify.
- Evidence records exact profile/model/tokenizer/runtime/device and tolerance. Do not require bitwise
  equality across different hardware.

Unset the test-only variable after the run in the same shell:

```powershell
Remove-Item Env:L2_M07_EMBEDDING_PROFILE_REF -ErrorAction SilentlyContinue
```

## 9. M01/M06/M08 and artifact-boundary integration

```powershell
uv run pytest tests/layer2/integration/chunking_embedding tests/layer2/e2e/checkpoints/test_cp_l2_04_retrieval_preparation.py -q
```

Expected:

- `DOCUMENT_TEXT`: M04→M07 works without M06.
- `SEMANTIC_TEXT`: exact accepted/human-reviewed M06 only; rejected/review-required/stale ACL input
  fails or invalidates dependent generation.
- M07 stages encrypted vector artifact and emits sealed ref-only events to M08.
- Required missing/failed embedding does not `COMMIT`; M07 never emits final `PUBLISHED`.
- Safe Layer 5 preview shows chunk/citation/profile/state, never body/vector in status.

## 10. Resource/performance report

```powershell
uv run pytest tests/layer2/performance/chunking_embedding -q
```

Record environment and report:

- chunk/embed throughput and p50/p95 latency;
- peak RSS with ≤2 reader pages + 1 embedding batch/work unit;
- token distribution, under-min/oversize/overlap/unexpected duplicates;
- primary/citation coverage and excluded reasons;
- eligibility, cache, provider failure/usage;
- 1→4 worker scaling only on independent non-provider-bottleneck workload.

Do not apply 10,000-record ingestion or Recall@k/MRR as M07 runtime acceptance. Empty metric
denominator must be `NOT_APPLICABLE(reason)`, not 100%.

## 11. Full repository verification

```powershell
uv run pytest
```

If the repository CI wrapper differs, use the pinned CI commands as authority. Skipped integration/
real-model tests due missing infrastructure remain explicitly blocked and cannot be reported PASS.

## 12. Evidence bundle

Only after gates run, create `integration/layer2/evidence/l2-m07-chunking-embedding-<date>.md` with:

- exact commit/branch and dirty-state disclosure;
- environment/service versions and test-tenant fixture roots;
- chunk/embedding/access/model/tokenizer profile roots;
- commands, timestamps, pass/fail/skip counts and report paths;
- fake versus real execution, local versus production-like environment;
- remaining M08/Layer 3/live-provider gates.

Do not edit checkpoint status merely because this guide or a test command exists.
