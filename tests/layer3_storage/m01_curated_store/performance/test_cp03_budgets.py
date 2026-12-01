from __future__ import annotations

import json
import statistics
import time
import tracemalloc
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m01_curated_store.application.commands.write_page import (
    WriteCuratedPage,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.audit import MemoryAuditAppender
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.models import Base
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.repositories import (
    SqlCuratedRepository,
)
from data_platform.layer3_storage.m01_curated_store.ports import ReferenceValidationResult
from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedWriteRequestV1


class _References:
    def validate(self, **values: object) -> ReferenceValidationResult:
        references = values["reference_ids"]
        assert isinstance(references, tuple)
        return ReferenceValidationResult(True, references)


def _request(size: int, run: int) -> CuratedWriteRequestV1:
    example = Path("specs/l3-m01-curated-store/contracts/examples/curated-write-v1.json")
    values: dict[str, Any] = json.loads(example.read_text())["valid"]
    template = values["items"][0]
    items = []
    for index in range(size):
        item = json.loads(json.dumps(template))
        item["row_key"] = f"customer:perf:{size}:{run}:{index}"
        item["business_key"] = f"P{size}-{run}-{index}"
        item["item_checksum"] = f"{index + 1:064x}"
        items.append(item)
    values.update(
        correlation_id=f"perf-{size}-{run}",
        artifact_id=f"artifact-perf-{size}-{run}",
        artifact_checksum=f"{run + 1:064x}",
        page_key=f"page-{size}-{run}",
        page_checksum=f"{size + run:064x}",
        expected_item_count=size,
        idempotency_key=f"org-demo:perf:{size}:{run}",
        items=items,
    )
    return CuratedWriteRequestV1.model_validate(values)


def _p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[max(0, int(len(ordered) * 0.95 + 0.999) - 1)]


@pytest.mark.integration
@pytest.mark.parametrize("page_size", [100, 500])
def test_bulk_page_has_bounded_queries_memory_and_local_timings(page_size: int) -> None:
    engine = create_engine("sqlite://")
    connection = engine.connect().execution_options(schema_translate_map={"layer3_curated": None})
    Base.metadata.create_all(connection)
    session = Session(bind=connection, expire_on_commit=False)
    query_counts: list[int] = []
    elapsed_ms: list[float] = []
    peak_mib: list[float] = []
    active_queries = 0

    def count_query(
        _connection: object,
        _cursor: object,
        _statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        nonlocal active_queries
        active_queries += 1

    event.listen(engine, "before_cursor_execute", count_query)
    try:
        service = WriteCuratedPage(
            SqlCuratedRepository(session), _References(), MemoryAuditAppender()
        )
        for run in range(5):
            request = _request(page_size, run)
            active_queries = 0
            tracemalloc.start()
            started = time.perf_counter()
            result = service.execute(request)
            elapsed_ms.append((time.perf_counter() - started) * 1000)
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            query_counts.append(active_queries)
            peak_mib.append(peak / (1024 * 1024))
            assert result.status == "COMMITTED"

        plan = session.execute(
            text(
                "EXPLAIN QUERY PLAN SELECT * FROM m01_memberships "
                "WHERE organization_id=:organization_id "
                "AND manifest_id=:manifest_id AND state=:state"
            ),
            {"organization_id": "org-demo", "manifest_id": "manifest-1", "state": "CURRENT"},
        ).all()
        plan_text = " ".join(str(row) for row in plan)
        metrics = {
            "page_size": page_size,
            "query_count_max": max(query_counts),
            "elapsed_ms_median": round(statistics.median(elapsed_ms), 3),
            "elapsed_ms_p95": round(_p95(elapsed_ms), 3),
            "peak_mib_max": round(max(peak_mib), 3),
            "query_plan": plan_text,
        }
        print(f"CP03_LOCAL_METRIC={json.dumps(metrics, sort_keys=True)}")
        assert max(query_counts) <= 14
        assert max(peak_mib) <= 128
        assert "INDEX" in plan_text.upper()
    finally:
        event.remove(engine, "before_cursor_execute", count_query)
        session.close()
        connection.close()
        engine.dispose()
