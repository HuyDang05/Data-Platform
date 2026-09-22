"""File-backed review policy snapshot."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

from data_platform.layer1.domain.review_policy import ReviewPolicy, load_review_policy

DEFAULT_POLICY_PATH = (
    Path(__file__).resolve().parents[5]
    / "infra"
    / "fixtures"
    / "review"
    / "review-policy-f006-v1.json"
)


class FileReviewPolicy:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or DEFAULT_POLICY_PATH

    def load(self) -> ReviewPolicy:
        payload = json.loads(self._path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("review policy must be an object")
        return load_review_policy(cast(dict[str, Any], payload))
