<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Đã composition và phục vụ câu hỏi đồ thị thật; checkpoint chính thức (CP05) vẫn chưa đạt.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research: L3-M03 — Knowledge Graph Store

All specification unknowns have a design decision. Runtime facts that require real
credentials remain explicit CP00/CP05 probes with fail-closed fallback; planning has no
unresolved clarification.

## 1. Store capability and capacity

**Decision**: use Neo4j AuraDB Free as approved, but run CP00 preflight before locking
constraint/index syntax, migration statements or fixture size. Record server/driver version,
all required CREATE/SHOW operations, connectivity, privileges and quotas.

**Rationale**: official limits currently state 200,000 nodes, 400,000 relationships and
1 GB storage. Edition/version qualifications differ for relationship key, existence and
type constraints.

**Alternatives considered**: assuming documentation equals deployed capability, PostgreSQL
graph emulation or local Neo4j as CP05 evidence are rejected.

Sources: [Aura quotas and limits](https://neo4j.com/docs/aura/quotas-and-limits/),
[constraint syntax](https://neo4j.com/docs/cypher-manual/current/schema/constraints/syntax/).

## 2. Deterministic identity and MERGE

**Decision**: create composite uniqueness constraints for stable/version/manifest/page keys
where the target supports them. MATCH constrained endpoints first, then MERGE the directed
relationship by deterministic non-null identity; verify immutable checksum/evidence before
updates.

**Rationale**: MERGE guarantees pattern existence, while constraints protect concurrent
idempotency. Nullable values are invalid MERGE identity. Bound endpoints avoid accidental
node creation and preserve original direction.

**Fallback**: if relationship uniqueness is unavailable, use bound endpoints plus
deterministic relation ID and root/count readback; use a relation-identity node only if
concurrency proof still fails.

**Alternatives considered**: CREATE, MERGE with an entire mutable property map and reversing
edges for business traversal are rejected.

Source: [Cypher MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/).

## 3. Transaction and recovery boundary

**Decision**: one bounded materialization page is one managed write transaction. Transaction
functions are idempotent and have no external side effects. A graph page receipt commits
with content; M04 acknowledgment occurs only after commit and root/count verification.

**Rationale**: managed transactions retry transient failures. A crash after commit/before
ack replays to UNCHANGED. An unknown client outcome is resolved by receipt/root readback.

**Alternatives considered**: transaction per node/edge, external acknowledgment inside the
transaction callback and distributed 2PC with M04 are rejected.

Sources: [Python driver transactions](https://neo4j.com/docs/python-manual/current/transactions/),
[query timeout/metadata](https://neo4j.com/docs/python-manual/current/query-advanced/).

## 4. Driver lifecycle and retry classification

**Decision**: pin the official `neo4j==6.4.1` package, which supports Python 3.12 and the
documented Neo4j 4.4/5.x/2025.x/2026.x server range. Share one driver per process,
create/close lightweight sessions per operation, never share sessions across threads. Map
official retryability into the project's bounded attempt/deadline/jitter policy.

**Rationale**: the driver is thread-safe; sessions are not. Integrity, tenant, mapping,
constraint and checksum errors are non-retryable. Transient lock/leader/availability/
transaction-limit errors may retry within budget.

**Alternatives considered**: new driver per page, unbounded driver retries and retrying
integrity errors are rejected.

Sources: [driver installation and compatibility](https://neo4j.com/docs/python-manual/current/install/),
[Neo4j 6.4 API/Python support](https://neo4j.com/docs/api/python-driver/current/),
[neo4j 6.4.1 package](https://pypi.org/project/neo4j/),
[status/error catalog](https://neo4j.com/docs/status-codes/current/errors/all-errors/).

## 5. M05 reader and endpoint completeness

**Decision**: add `L3-M03` to M05 V2 consumer enum. Before admitting any edge, build a
complete `entity_id → type/snapshot checksum` index from the exact sealed batch and prove
by producer test that every relation endpoint resolves in that batch.

**Fallback**: if completeness is false, add exact endpoint bindings. Optional fields remain
V2 only when old semantics/root are unchanged and M03 fails closed when absent; otherwise
publish V3 and retain V2 compatibility tests.

**Rationale**: relation refs currently carry endpoint IDs but not endpoint types/snapshot
refs, so type/direction cannot be proven from a relation alone.

**Alternatives considered**: querying M05 private tables, trusting relation type without
endpoint evidence or looking up latest entities are rejected.

## 6. M06 accepted-only and semantic mapping

**Decision**: add `L3-M03` to M06 V1 consumer enum and apply the accepted-only validator
to M01 and M03. M03 accepts artifact refs only from its accepted-only page, revalidates the
exact body and never calls `read_payloads`.

`RelationshipClaimV1.upstream_relation` is the exact dedupe key. Other semantic relation
types require explicit mapping. Claim/Topic/Policy stay disabled until a versioned mapping
binds artifact kind, semantic key, schema/policy roots, endpoint rules and evidence.

**Rationale**: direct artifact reads can technically request rejected refs, M06 has no
TOPIC/POLICY kinds, and protected payload is out of scope.

**Alternatives considered**: generic enum conversion, parsing protected text and mapping
`MENTIONS_POLICY` to a Policy node are rejected.

## 7. M04 and M01 dependency boundary

**Decision**: keep M08 reader M04-only. M03 consumes M04-issued route, reference receipt,
checkpoint, completed receipt and head through consumer ports. Until M04 exists, composition
reports `WAITING_FOR_L3_M04`.

MVP reads exact M05/M06 directly. M01 requires no delta; its public read port is optional
cross-check only. Document remains disabled until a narrow exact identity projection exists.

**Rationale**: M04 owns authority and M05/M06 own graph truth. Copying M02 private M04
dataclasses or reading M01 storage would create a false authority.

## 8. Current membership and visibility lag

**Decision**: store manifest memberships independently from graph identities. Apply M04
visibility command with completed receipt, expected prior head and graph projection CAS in
one graph transaction. Every CURRENT read compares the request token to the graph projection.

**Rationale**: Neo4j and the future M04 catalog have no common transaction. A CAS-ahead graph
must return VISIBILITY_LAG, not mixed or silently old data. Late v1 fails CAS; tombstone is
membership-local and history remains.

**Alternatives considered**: current flags on stable nodes, manifest arrays, selecting
latest inside M03 and serving old head on lag are rejected.

## 9. Fixed bounded read queries

**Decision**: implement only static NEIGHBORS and PATH query templates selected from closed
type/direction enums. Parameterize all values, compile depth only from 1–3, enforce tenant
and membership on every traversed node and both edge endpoints, and ORDER BY before
LIMIT/cursor.

**Rationale**: LIMIT alone does not guarantee order. Dynamic labels/types vary by deployed
version; caller-built Cypher is an injection and compatibility risk.

**Alternatives considered**: arbitrary Cypher, unbounded variable-length paths, application
post-filtering and raw caller labels/types are rejected.

Sources: [path patterns](https://neo4j.com/docs/cypher-manual/current/patterns/reference/path-patterns-and-graph-patterns/),
[LIMIT](https://neo4j.com/docs/cypher-manual/current/clauses/limit/),
[parameters](https://neo4j.com/docs/cypher-manual/current/syntax/parameters/).

## 10. Migration and rollback

**Decision**: use an M03-owned, versioned and idempotent graph migration/constraint catalog
with a graph ledger node. Migration re-run is safe. Rollback is capability disablement plus
forward compensation; never drop a real Aura graph or historical identities.

**Rationale**: Alembic is SQL-specific and M01/M02 schemas are not M03 storage. Forward-only
repair preserves audit/rebuild safety.

**Alternatives considered**: placing graph state in M01/M02 SQL migrations, destructive
downgrade or deleting Aura data to reset tests are rejected.

## 11. Aura operational lifecycle

**Decision**: preflight/resume the Free instance before integration/demo and keep the graph
rebuildable from exact L2 manifests. Never use the real instance for destructive cleanup.

**Rationale**: Aura Free auto-pauses after 72 hours of inactivity and can be deleted after
remaining paused more than 30 days.

Source: [Aura instance actions](https://neo4j.com/docs/aura/managing-instances/instance-actions/).
