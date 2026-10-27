# CP-L2-01 M03 document extraction evidence — 2026-10-27

## Scope and verdict

`PASS LOCAL / CP-L2-01 IN PROGRESS` for Google Drive-published PDF, DOCX and TXT only. OCR, image
extraction, Google-native documents, CSV, SharePoint, S3, LLM calls and business interpretation are
excluded. Production activation remains closed.

## Reproducibility identity

- Baseline commit: `4f8dc971459d85addb0ed558eea2372f9ae71ee2` on `main`.
- Baseline tree: `c44fbe9c970763eac5bc429bafa36b47e1e0c1f9`.
- Implementation state: dirty/uncommitted working tree; no implementation commit is claimed.
- Environment: Windows 11 `10.0.26300`, Python 3.12.11.
- Migration lineage: `l2m02_0001` → `l2m03_0001`.
- Parsers: `pypdf==6.21.2`, `python-docx==1.2.0`, bounded M03 UTF-8 decoder `1.0.0`.
- `uv.lock` SHA-256: `c5d5e3fd79ffb6ad0a5af4036c5d5624db81af297d92b985b1009dab3f9c88c8`.
- Policy source SHA-256: `7245ee3e7cfaed3db1582fc6f61c83b2696db85673c924352c538651b5b2326e`;
  registered policy `document-extraction-mvp/1.0`.

## Golden fixture identity

| Fixture | File SHA-256 | Embedded raw SHA-256 |
| --- | --- | --- |
| `drive-pdf-v2.json` | `3a427d47e15d8951f06e2d99d145417924d9b42eaa85aea5904fe205a17db8bf` | `0ccd4a1f3084d5d80ff344c1865847176d9fcda06151b160562ae44ca86b66eb` |
| `drive-docx-v2.json` | `7b286bf45a03a455c2f1ac70fba29816a376e0ebaaec031730266e798130dea0` | `d25d4f8925726d67664b414dbec79e9b381c73d53b0856809dceca472da6b471` |
| `drive-txt-v2.json` | `af623f23dc3ef509d21752951def2c4e3b4a4fc2ef63742909ed04618a8bff39` | `e66bb1480cb7f0273063bff7b539f3b81cd2b214858685b989bb421cda6f88bd` |

## Gate results

- Full suite: `696 passed, 3 skipped, 2 warnings in 53.09s`; coverage `85.78%` (required 85%).
- M03 domain/application focused coverage: `97%` (required 90%).
- Ruff: passed. Mypy: no issues in 814 source files. Contract verifier: passed.
- Architecture script and `git diff --check`: passed; the latter emitted CRLF conversion warnings.
- Contract suite: 23 passed. M03 unit suite: 41 passed with a unique `--basetemp`.
- Local PDF/DOCX/TXT checkpoint suite: 3 passed; M03→M04 boundary: 1 passed.
- Security/performance: 5 passed. No xfails.
- Skips: live Drive acceptance, live M03 PostgreSQL persistence and the pre-existing live Atlas gate.
- Warnings: FastAPI/httpx and anyio deprecations. The shared `.tmp/pytest` path has a Windows ACL
  failure; the unchanged tests pass with a unique repository-local `--basetemp` and cache path.
- Online `alembic upgrade head` was not run because no disposable PostgreSQL URL was supplied; the
  migration structure/offline tests pass and no external database was mutated.

## Remaining acceptance

Live Drive owner/consumer evidence, real PostgreSQL migration/persistence, real transport and a
production content-store adapter are still required. The local content store rejects production
profiles. Global M03 composition remains opt-in and business runtime mounting remains closed.

