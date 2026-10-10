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
| Foundation migration | `f000_0001` |
| Layer 1 migrations | empty reserved namespace |
| Layer 1 contracts | DRAFT, not executable |
| Layer 2 runtime | absent |

Provider and document-processing SDKs are intentionally absent from direct dependencies until
their owning Layer 1 module reaches an approved contract checkpoint.
