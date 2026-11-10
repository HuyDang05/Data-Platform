"""ASGI entry point for the durable local-business profile."""

from __future__ import annotations

import os
from pathlib import Path

import uvicorn

from .local_business import LocalBusinessRuntime, create_local_business_app

ROOT = Path(__file__).resolve().parents[3]
DATABASE = Path(
    os.environ.get(
        "DATA_PLATFORM_LOCAL_BUSINESS_DB",
        str(ROOT / ".runtime" / "local-business" / "local-business.db"),
    )
)
app = create_local_business_app(LocalBusinessRuntime(DATABASE))


def main() -> None:
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
