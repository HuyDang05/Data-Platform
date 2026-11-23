"""One-off backfill of the L3-M01 entity lookup index (revision ``l3m01_0003``).

Pages written before ``l3m01_0003`` have no lookup rows:

* record keys are derived from the curated records already in ``m01_curated_objects``;
* member output refs need the exact M04 output checksum of each member, which L3-M01 never
  stored: they are read back (read-only) from the sealed L2-M05 batches the store materialized.

Both inserts ignore existing rows, so the script is idempotent and resumable. Without
``--apply`` it only counts what it would write.

Usage::

    python scripts/backfill_l3m01_lookup_keys.py            # dry run (counts only)
    python scripts/backfill_l3m01_lookup_keys.py --apply
"""

from __future__ import annotations

import argparse
import sys
import time
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text

from data_platform.bootstrap import _close_runtime, build_runtime
from data_platform.foundation.infrastructure.configuration.settings import (
    EnvironmentConfiguration,
)
from data_platform.layer2.entity_resolution.public.v2 import EntityResolutionBatchReadRequestV2
from data_platform.layer3.curated_store.domain.lookup_keys import RECORD_KEY_FIELDS
from data_platform.layer3.curated_store.infrastructure.db.lookup_index import (
    insert_ignore,
    record_key_rows,
)
from data_platform.layer3.curated_store.infrastructure.db.models import (
    ARTIFACT_VERSIONS,
    MEMBER_OUTPUT_REFS,
    RECORD_LOOKUP_KEYS,
)
from data_platform.layer3.curated_store.infrastructure.db.runtime import (
    build_curated_database_runtime,
)
from data_platform.layer3.runtime import Layer2Readers

_FIELDS = ", ".join(
    f"body -> 'fields' -> '{path}' AS \"{path}\"" for path in sorted(RECORD_KEY_FIELDS)
)
_RECORDS = text(
    f"SELECT organization_id, body ->> 'item_checksum' AS checksum, {_FIELDS} "  # noqa: S608 - constant allowlisted paths
    "FROM layer3_curated.m01_curated_objects WHERE object_kind = 'CURATED_RECORD'"
)


def _record_rows(session: Any) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    result = session.execute(_RECORDS.execution_options(yield_per=2000))
    for row in result.mappings():
        fields = {path: row[path] for path in RECORD_KEY_FIELDS if row[path] is not None}
        rows.extend(record_key_rows(row["organization_id"], row["checksum"], fields))
    return rows


def _member_rows(session: Any, reader: Any) -> list[dict[str, Any]]:
    artifacts = session.execute(
        select(
            ARTIFACT_VERSIONS.c.organization_id,
            ARTIFACT_VERSIONS.c.artifact_id,
            ARTIFACT_VERSIONS.c.artifact_version,
            ARTIFACT_VERSIONS.c.artifact_checksum,
        ).where(ARTIFACT_VERSIONS.c.producer_module == "L2-M05")
    ).all()
    rows: list[dict[str, Any]] = []
    for organization_id, artifact_id, version, checksum in artifacts:
        request = EntityResolutionBatchReadRequestV2(
            organization_id=organization_id,
            consumer_module="L3-M01",
            batch_id=UUID(artifact_id),
            batch_version=version,
            root_checksum=checksum,
            page_size=500,
        )
        cursor: str | None = None
        while True:
            page = reader.read_page(request.model_copy(update={"cursor": cursor}))
            rows.extend(
                {
                    "organization_id": organization_id,
                    "member_version_id": item.member.member_version_id,
                    "entity_id": item.entity_id,
                    "entity_type": str(item.member.entity_type.value),
                    "output_checksum": item.member.normalized_output.checksum,
                }
                for item in page.memberships
            )
            cursor = page.next_cursor
            if cursor is None:
                break
        print(f"  M05 batch {artifact_id} v{version}: {len(rows)} member refs so far", flush=True)
    return rows


def _count(session: Any, table: Any) -> int:
    return int(session.execute(select(func.count()).select_from(table)).scalar_one())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="write the rows (default: count)")
    arguments = parser.parse_args(argv)
    settings = EnvironmentConfiguration()
    runtime = build_runtime()
    database = build_curated_database_runtime(settings, cursor_signing_key=b"\0" * 32)
    try:
        reader = Layer2Readers.from_layer2(runtime.layer2).entity_batch
        if reader is None:
            print("L2-M05 reader is not composed (enable the Layer 2 runtime)", file=sys.stderr)
            return 2
        started = time.monotonic()
        with database.session_factory() as session:
            keys = _record_rows(session)
            print(f"record lookup keys derived: {len(keys)}", flush=True)
            refs = _member_rows(session, reader)
            print(f"member output refs read from L2-M05: {len(refs)}", flush=True)
            if not arguments.apply:
                print("dry run: nothing written (pass --apply)")
                return 0
            insert_ignore(session, RECORD_LOOKUP_KEYS, keys)
            insert_ignore(session, MEMBER_OUTPUT_REFS, refs)
            session.commit()
            print(
                f"stored: {_count(session, RECORD_LOOKUP_KEYS)} keys, "
                f"{_count(session, MEMBER_OUTPUT_REFS)} refs "
                f"({time.monotonic() - started:.1f} s)"
            )
        return 0
    finally:
        database.engine.dispose()
        _close_runtime(runtime)


if __name__ == "__main__":
    raise SystemExit(main())
