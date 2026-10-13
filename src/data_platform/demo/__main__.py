"""Run the opt-in local management console demo."""

from __future__ import annotations

import uvicorn

from data_platform.demo.runtime import build_demo_runtime, create_demo_process


def main() -> None:
    runtime = build_demo_runtime()
    try:
        runtime.foundation.migration.require_compatible()
        uvicorn.run(
            create_demo_process(runtime),
            host=runtime.foundation.settings.bind_host,
            port=runtime.foundation.settings.api_port,
            log_config=None,
        )
    finally:
        runtime.close()


if __name__ == "__main__":
    main()
