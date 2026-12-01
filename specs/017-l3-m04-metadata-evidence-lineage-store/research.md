<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Thêm task định kỳ phân giải tham chiếu nguồn để lineage hết UNRESOLVED.
> - Chưa tính số liệu lag.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research: L3-M04 — Metadata, Evidence & Lineage Store

All specification unknowns are resolved below with fail-closed design decisions. This does not claim
implementation or checkpoint evidence exists.

## R-01 — Persistence owner and technology

**Decision**: use existing PostgreSQL with an L3-M04-owned `layer3_catalog` schema, independent
Alembic version table and least-privilege migrator/writer/reader roles. Add no datastore.

**Rationale**: registry, leases, receipts, CAS heads and indexed references require durable relational
constraints/transactions already used by M01/M02. This follows ADR-L3-004/007.

**Alternatives considered**: OpenMetadata (expansion only); Neo4j authority (M03-owned projection);
reuse M01 schema (ownership violation); in-memory state (not recoverable).

## R-02 — Published manifest gap

**Decision**: retain `PublishedManifestReaderV2`; add optional completeness, quality, lineage/workflow/
input/policy roots and make the current producer populate them. M04 requires them. Add a separate
`PublishedManifestCursorReaderV1` for deterministic published/head scans.

**Rationale**: V2 is real and composition-wired. Optional additions preserve old parsing; listing is a
different query and must not expose persistence models.

**Alternatives considered**: consume `ArtifactManifestV1` (wrong shape/groups); private M08 access;
immediate V3 (unnecessary for compatible additions); many companion readers (fragmented truth).

## R-03 — Canonical lifecycle event

**Decision**: canonicalize on public `layer2.artifact-manifest.{published,superseded,revoked}.v1`.
Accept `layer2.m08.manifest.published.v1` only in one normalization adapter and retire it after zero-use evidence.

**Rationale**: the owner-neutral public name already exists. Cursor reconciliation, not event delivery,
is authoritative.

**Alternatives considered**: both names forever; thesis-only name; event-only intake.

## R-04 — Queue claim, lease and fencing

**Decision**: claim small eligible job batches with `FOR UPDATE SKIP LOCKED`; increment revision and
fencing token on acquisition/renewal. Every progress mutation predicates on org, job, revision and fence.

**Rationale**: PostgreSQL documents `SKIP LOCKED` for queue-like consumers, not general reads; fencing
protects against expired workers. SQLAlchemy 2 supports the locking clause.

**Alternatives considered**: process lock; broker ownership alone; advisory locks; `SKIP LOCKED` for head reads.

References: [PostgreSQL SELECT locking](https://www.postgresql.org/docs/current/sql-select.html),
[SQLAlchemy `with_for_update`](https://docs.sqlalchemy.org/en/20/core/selectable.html).

## R-05 — Worker delivery and retries

**Decision**: assume at-least-once execution. Tasks carry exact references only, are idempotent, acknowledge
after durable outcome and use explicit bounded backoff/jitter. M04 state, not task backend state, is truth.

**Rationale**: Celery 5.6 states late-ack work can execute more than once and retries are not automatic.

**Alternatives considered**: exactly-once broker; infinite retry; task-success receipt; payload messages.

Reference: [Celery 5.6 task semantics](https://docs.celeryq.dev/en/stable/userguide/tasks.html).

## R-06 — Cross-store transaction boundary

**Decision**: use a durable saga. Each M04 transition/checkpoint/outbox effect is one PostgreSQL
transaction. Store commits occur independently; M04 verifies exact results and reconciles unknown outcomes.
Never destructively compensate owner data.

**Rationale**: PostgreSQL and Neo4j share no transaction; immutable identities and public roots provide convergence.

**Alternatives considered**: 2PC; direct store writes; delete compensation; best-effort ack.

## R-07 — Idempotency and conflict identities

**Decision**: deterministic keys at manifest, trigger-independent job, route and page levels. Unique
constraints store exact replay once; alternate checksum on a semantic identity is integrity failure.

**Rationale**: distinguishes an artifact reused across manifests while detecting corrupt version reuse.

**Alternatives considered**: event ID; artifact ID alone; blind conflict-update.

## R-08 — Monotonic head and store visibility

**Decision**: M04 owns materialized head. After receipt completion it sends idempotent visibility commands,
verifies store tokens and conditionally updates head only if version increases and revision matches.

**Rationale**: PostgreSQL re-evaluates conditional update predicates after concurrent row changes; checking
rowcount implements CAS. Store tokens prevent mixed snapshots.

**Alternatives considered**: head-before-visibility; reuse M08 head; last-writer-wins; distributed transaction.

Reference: [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

## R-09 — Evidence/source acquisition and M07 boundary

**Decision**: widen M04/M05/M06 only for safe `L3-M04` metadata/evidence projections. Provider-specific
source fields come from their owners. M02 returns catalog/evidence/source roots after vector verification.
M07 payload authorization remains `L3-M02` only.

**Rationale**: M04 needs provenance, not business bodies or vector bytes.

**Alternatives considered**: M04 opens M07 payload; private L2 queries; copy sealed/raw; infer provider fields.

## R-10 — Lineage representation and reads

**Decision**: normalized `CatalogObject`, `SourceReference`, `EvidencePointer` and typed `LineageEdge`
rows with indexed forward/reverse adjacency and bounded recursive traversal. Signed cursors bind tenant,
selector, query, anchor and ordering watermark.

**Rationale**: supports manifest/artifact/entity/chunk/claim lookup without duplicating M03 business graph.

**Alternatives considered**: arbitrary recursion from L4; Neo4j-only lineage; one JSON blob per object;
precomputed full paths.

## R-11 — Absence and required links

**Decision**: provider fields use `PRESENT | NOT_PROVIDED | NOT_APPLICABLE`. A link is required only
when the producer contract and artifact kind require it. Required absence blocks completion; optional
absence returns `PARTIAL` with named gaps.

**Rationale**: Drive metadata is not universal and Mongo records do not have PDF page/line locators.

**Alternatives considered**: ambiguous null/empty string; invented digest; document locators for records;
silent missing required links.

## R-12 — Rebuild and retention

**Decision**: guarded rebuild reuses cursor/intake into a disposable target. Preflight every exact entry;
any required retention gap returns `REBUILD_NOT_POSSIBLE`; partial rebuild never becomes current.

**Rationale**: only public owners can truthfully serve retained artifacts.

**Alternatives considered**: production catalog copy; partial current; private L2 tables; manifest-only success.

## R-13 — Migration/session pattern

**Decision**: independent Alembic chain; bounded SQLAlchemy session factory with hidden parameters,
`expire_on_commit=False` and transaction-scoped roles. Use cases own explicit transactions; repositories
never commit implicitly or hold transactions across external calls.

**Rationale**: matches M01/M02 and keeps transaction boundaries visible.

**Alternatives considered**: shared foundation head; repository autocommit; long session across I/O;
application startup schema creation.

References: [SQLAlchemy Session basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html),
[transaction management](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html).

## R-14 — Performance and evidence

**Decision**: fixed manifest IDs/roots; separate queue, L2, catalog, store, verify and total time;
cold/warm repetitions; reference counts separate from record/node/vector counts. Correctness/security remain gates.

**Rationale**: thesis budgets are fixture targets, not achieved facts; component timing identifies ownership.

**Alternatives considered**: one wall-clock number; references equal records; fake-store benchmark;
waive lineage verification to meet time.
