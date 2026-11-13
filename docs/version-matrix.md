# Architecture Reset version matrix

| Component | Pinned version / state |
| --- | --- |
| Python | 3.12.11 |
| uv | 0.12.7 |
| FastAPI | 0.141.1 |
| Pydantic / Settings | 2.13.5 / 2.15.0 |
| SQLAlchemy / Alembic / psycopg | 2.0.52 / 1.19.2 / 3.3.5 |
| Celery / Redis client | 5.6.3 / 6.4.0 |
| Cryptography / PyMongo | 50.0.2 / 4.19.0 |
| PostgreSQL image | 17.11 bookworm, digest pinned in Compose |
| Redis image | 7.4.11 bookworm, digest pinned in Compose |
| Node.js / npm (L5-M02 supported) | Node `^20.19.0`, `^22.13.0` or `>=24.0.0`; npm 10.9.2 used for this evidence run |
| Node.js evidence host | 23.7.0 (unsupported by current Vitest/eslint visitor-key engine ranges; do not use for release sign-off) |
| React / React DOM | 19.3.1 / 19.3.1 |
| TypeScript / Vite | 5.9.3 / 7.3.7 |
| React Router / TanStack Query | 7.18.4 / 5.104.2 |
| React Hook Form / Zod | 7.90.0 / 4.6.7 |
| Ant Design / icons | 6.6.5 / 6.1.0 |
| openapi-typescript / openapi-fetch | 7.13.0 / 0.17.0 |
| Vitest / Playwright | 4.1.12 / 1.64.1 |
| Foundation migration | `f000_0001` |
| Layer 1 migration head | `l1m03_0002`; automated head check passes; fresh/upgrade live cutover evidence pending |
| Layer 1 contracts | Mixed DRAFT/implemented; see `integration/layer1/contract-registry.md` |
| Six core connector adapters | Injected-client metadata adapters; all `BETA`, VIEW-only |
| Layer 2 modules | M01-M08 implemented; M06-M08 not configured by default; live production evidence pending |

PyMongo is now pinned for the MongoDB Atlas onboarding increment; the other provider SDKs remain
outside the core dependency set. Adapters consume narrow injected client protocols. Live-provider
evidence is still required before any connector becomes `AVAILABLE`.

L5-M02 versions are exact in `frontend/management-web-app/package.json` and
`package-lock.json`. Release/CI must use one of the supported Node ranges above. The local Node 23
run is useful regression evidence but is explicitly not release-sign-off evidence.
