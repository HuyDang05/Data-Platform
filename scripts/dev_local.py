"""Prepare and run the no-Docker Demo-0..5 API and management console."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from uuid import uuid4

import uvicorn
from alembic import command
from alembic.config import Config

from data_platform.demo.runtime import DemoRuntime, build_demo_runtime, create_demo_process
from data_platform.demo.seed_data import prepare_demo_business_data
from data_platform.foundation.infrastructure.db.migrations import MigrationRunner

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LAYER1_DEMO_HEAD = "l1m03_0002"


def prepare_demo(
    runtime: DemoRuntime,
    *,
    project_root: Path = PROJECT_ROOT,
    seed: bool = True,
) -> dict[str, object]:
    """Apply only reviewed demo migrations and prepare one repeatable source."""
    MigrationRunner(runtime.foundation.database.engine).upgrade()
    layer1_config = Config(str(project_root / "alembic-layer1.ini"))
    command.upgrade(layer1_config, LAYER1_DEMO_HEAD)
    runtime.foundation.migration.require_compatible()
    demo_rows: dict[str, int] = {}
    if seed:
        demo_rows = prepare_demo_business_data(runtime.foundation.database.engine)
        runtime.service.prepare_demo_source()
    observation = runtime.foundation.health.execute(uuid4())
    status = getattr(observation, "status", "unknown")
    return {
        "health": status,
        "foundation_migration": "f000_0001",
        "layer1_migration": LAYER1_DEMO_HEAD,
        "demo_rows": demo_rows,
        "seeded": seed,
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-seed", action="store_true")
    parser.add_argument("--prepare-only", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    runtime = build_demo_runtime()
    try:
        report = prepare_demo(runtime, seed=not arguments.no_seed)
        print(json.dumps(report, sort_keys=True))
        if arguments.prepare_only:
            return 0
        print(f"Management Console: http://{arguments.host}:{arguments.port}")
        print("Press Ctrl+C to stop cleanly. No database, volume, or secret file is deleted.")
        uvicorn.run(
            create_demo_process(runtime),
            host=arguments.host,
            port=arguments.port,
            log_config=None,
        )
        return 0
    finally:
        runtime.close()


if __name__ == "__main__":
    raise SystemExit(main())
