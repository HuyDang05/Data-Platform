# Version matrix

Updated: 2026-11-20. Exact pins live in `pyproject.toml` / `uv.lock` and
`frontend/management-web-app/package.json` / `package-lock.json`; this table mirrors them.

## Backend

| Component | Pinned version / state |
| --- | --- |
| Python | 3.12.11 |
| uv | 0.12.7 |
| FastAPI / Uvicorn | 0.141.1 / 0.52.4 |
| Pydantic / Settings | 2.13.5 / 2.15.0 |
| SQLAlchemy / Alembic / psycopg | 2.0.52 / 1.19.2 / 3.3.5 |
| Celery / Redis client | 5.6.3 / 6.4.0 |
| Cryptography | 50.0.2 |
| PyMongo (L1 MongoDB adapter) | 4.19.0 |
| google-api-python-client / google-auth (L1 Google Drive adapter) | 2.187.0 / 2.41.1 |
| httpx | 0.28.1 |
| pypdf / python-docx (L2-M03) | 6.21.2 / 1.2.0 |
| phonenumbers (L2-M04) | 9.0.41 |
| tzdata / uuid6 / idna | 2026.5 / 2025.0.1 / 3.20 |

`embedding` dependency group (default group; L2-M07 profile B, CPU wheels from the PyTorch CPU index;
images that do not need it can use `--no-group embedding`):

| Component | Version |
| --- | --- |
| torch | 2.15.0 (+cpu) |
| transformers / sentence-transformers / tokenizers | 5.22.1 / 6.2.0 / 0.23.3 |
| huggingface-hub / safetensors / numpy / regex | 2.4.0 / 0.8.0 / 2.5.4 / 2026.9.29 |
| Model | `BAAI/bge-m3` revision `5617a9f61b028005a4858fdac845db406aefb181`, files pinned by SHA-256 (`BGE_M3_CPU_V1`) |

`dev` group: pytest 9.1.1, pytest-cov 7.1.0, mypy 2.3.1, ruff 0.16.6, jsonschema 4.25.1,
detect-secrets 1.5.0.

External services (development): PostgreSQL on Supabase (session pooler), Redis Cloud (256 clients),
Gemini `gemini-3.1-flash-lite` for optional M06 assist (free tier, budgets configured in `.env`).

## Migrations

| Chain | Version table schema | Head |
| --- | --- | --- |
| Foundation | — | `f000_0001` |
| Layer 1 | `layer1_integration` | `l1m03_0002` (`l1m01_0001` → `l1m03_0001` → `l1m03_0002`) |
| Layer 2 | `layer2_processing` | `l2w5_0001` |

Layer 2 chain: `l2m01_0001` → `l2m02_0001` → `l2m03_0001` → `l2m04_0001` → `l2m05_0001` →
`l2r_0001` → `l2w1_0001` → `l2w2_0001` → `l2w3_0001` → `l2w4_0001` → `l2m06_0001` → `l2m07_0001`
→ `l2m08_0001` → `l2c_0001` → `l2c_0002` → `l2w5_0001`.

## Frontend (`frontend/management-web-app`)

| Component | Version |
| --- | --- |
| Node.js | `^20.19.0`, `^22.13.0` or `>=24.0.0` (Node 23 is unsupported for release sign-off) |
| React / React DOM | 19.3.1 / 19.3.1 |
| TypeScript / Vite | 5.9.3 / 7.3.7 |
| React Router / TanStack Query | 7.18.4 / 5.104.2 |
| React Hook Form / Zod | 7.90.0 / 4.6.7 |
| Ant Design / icons | 6.6.5 / 6.1.0 |
| openapi-typescript / openapi-fetch | 7.13.0 / 0.17.0 |
| Vitest / Playwright / ESLint | 4.1.12 / 1.64.1 / 9.38.0 |

## Infrastructure images (Docker profile)

| Component | Version |
| --- | --- |
| PostgreSQL | 17.11 bookworm, digest pinned in Compose |
| Redis | 7.4.11 bookworm, digest pinned in Compose |
