"""Move inline L2-M04 batch pages into the M04 content store.

Older runtimes stored every normalized record of a NORMALIZATION_BATCH page
inline in ``layer2_processing.m04_batch_pages`` (~3.5 MB per 500 records),
which filled the operational database on large NoSQL collections.  The current
runtime writes a checksum-verified pointer instead.  This script converts the
legacy rows in place without changing their identity or checksum, so readers
(M05, management API) see exactly the same pages afterwards.

The operation is idempotent and resumable.  Stop the workers first: an old
runtime cannot read pointer rows.

Usage::

    python scripts/offload_m04_batch_pages.py --dry-run
    python scripts/offload_m04_batch_pages.py --vacuum
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

from sqlalchemy import select, text, update

from data_platform.foundation.infrastructure.configuration.settings import (
    EnvironmentConfiguration,
)
from data_platform.foundation.infrastructure.db.session import create_database_runtime
from data_platform.layer2.cleaning_normalization.infrastructure.content import (
    LocalNormalizationContentStore,
)
from data_platform.layer2.cleaning_normalization.infrastructure.db.models import BATCH_PAGES
from data_platform.layer2.cleaning_normalization.infrastructure.db.repositories import (
    PAGE_CONTENT_REFERENCE_PREFIX,
    encode_page_reference,
)

ROOT = Path(__file__).resolve().parents[1]


def _content_root(settings: EnvironmentConfiguration) -> Path:
    configured = settings.layer2_content_root or os.environ.get(
        "DATA_PLATFORM_LAYER2_CONTENT_ROOT"
    )
    base = Path(configured) if configured else ROOT / ".runtime" / "layer2"
    return base / "m04"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="report only")
    parser.add_argument(
        "--vacuum",
        action="store_true",
        help="run VACUUM FULL on m04_batch_pages afterwards to return space",
    )
    arguments = parser.parse_args(argv)
    settings = EnvironmentConfiguration()
    if settings.profile == "production_like":
        print("ERROR: production-like profiles use the object store; refusing.", file=sys.stderr)
        return 2
    content = LocalNormalizationContentStore(_content_root(settings))
    database = create_database_runtime(settings)
    prefix_length = len(PAGE_CONTENT_REFERENCE_PREFIX)
    try:
        with database.session_factory() as session:
            rows = session.execute(
                select(
                    BATCH_PAGES.c.organization_id,
                    BATCH_PAGES.c.identity,
                    text("length(safe_payload) AS size"),
                ).where(
                    text(
                        "substring(safe_payload from 1 for :n) <> :prefix",
                    ).bindparams(n=prefix_length, prefix=PAGE_CONTENT_REFERENCE_PREFIX)
                )
            ).all()
        total = sum(int(row.size or 0) for row in rows)
        print(f"inline pages: {len(rows)} ({total / 1024 / 1024:.1f} MB)")
        if arguments.dry_run:
            return 0
        moved = 0
        for row in rows:
            with database.session_factory() as session, session.begin():
                current = session.execute(
                    select(BATCH_PAGES.c.safe_payload, BATCH_PAGES.c.checksum)
                    .where(
                        BATCH_PAGES.c.organization_id == row.organization_id,
                        BATCH_PAGES.c.identity == row.identity,
                    )
                    .with_for_update()
                ).one_or_none()
                if current is None or current.safe_payload is None:
                    continue
                body = bytes(current.safe_payload)
                if body.startswith(PAGE_CONTENT_REFERENCE_PREFIX):
                    continue
                digest = hashlib.sha256(body).hexdigest()
                if digest != current.checksum:
                    print(f"SKIP checksum mismatch: {row.identity}", file=sys.stderr)
                    continue
                staging_key, content_checksum, _ = content.stage(row.organization_id, body)
                content_key = content.seal(row.organization_id, staging_key, content_checksum)
                session.execute(
                    update(BATCH_PAGES)
                    .where(
                        BATCH_PAGES.c.organization_id == row.organization_id,
                        BATCH_PAGES.c.identity == row.identity,
                    )
                    .values(safe_payload=encode_page_reference(content_key, content_checksum))
                )
            moved += 1
            if moved % 25 == 0:
                print(f"  moved {moved}/{len(rows)}", flush=True)
        print(f"moved {moved} pages to {_content_root(settings)}")
        if arguments.vacuum:
            with database.engine.connect() as connection:
                connection = connection.execution_options(isolation_level="AUTOCOMMIT")
                connection.execute(text("VACUUM FULL ANALYZE layer2_processing.m04_batch_pages"))
            print("VACUUM FULL completed")
    finally:
        database.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
