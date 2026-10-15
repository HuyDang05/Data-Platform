# Architecture Reset version matrix

| Component | Pinned version / state |
| --- | --- |
| Python | 3.12.11 |
| uv | 0.12.7 |
| FastAPI | 0.141.1 |
| Pydantic / Settings | 2.13.5 / 2.15.0 |
| SQLAlchemy / Alembic / psycopg | 2.0.52 / 1.19.2 / 3.3.5 |
| Celery / Redis client | 5.6.3 / 6.4.0 |
| PostgreSQL image | 17.11 bookworm, digest pinned in Compose |
| Redis image | 7.4.11 bookworm, digest pinned in Compose |
| Node.js / npm (L5-M02) | 23.7.0 / 10.9.2 |
| React / React DOM | 19.3.1 / 19.3.1 |
| TypeScript / Vite | 5.9.3 / 7.1.12 |
| React Router / TanStack Query | 7.14.0 / 5.104.2 |
| React Hook Form / Zod | 7.90.0 / 4.6.5 |
| Ant Design / icons | 6.6.5 / 6.1.0 |
| openapi-typescript / openapi-fetch | 7.13.0 / 0.17.0 |
| Vitest / Playwright | 3.2.4 / 1.64.1 |
| Foundation migration | `f000_0001` |
| Layer 1 migrations | empty reserved namespace |
| Layer 1 contracts | DRAFT, not executable |
| Layer 2 runtime | absent |

Provider and document-processing SDKs are intentionally absent from direct dependencies until
their owning Layer 1 module reaches an approved contract checkpoint.

L5-M02 versions are exact in `frontend/management-web-app/package.json` and
`package-lock.json`. Vitest remains on 3.2.4 because its 4.x engine excludes the repository's
current Node 23 runtime.
