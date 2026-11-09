"""Fail-closed P5 preflight for operator-supplied M06/M07 model profiles."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from data_platform.layer2.chunking_embedding.infrastructure.runtime_profile import (
    load_m07_runtime_profile,
)
from data_platform.layer2.semantic_enrichment.infrastructure.runtime_profile import (
    load_m06_runtime_profile,
)


def _configured(name: str) -> str | None:
    value = os.getenv(name)
    return value.strip() if value and value.strip() else None


def run_preflight() -> tuple[dict[str, Any], int]:
    result: dict[str, Any] = {"contract": "data-platform.layer2.model-preflight.v1"}
    invalid = False
    ready = True
    m06_path = _configured("M06_REAL_MODEL_PROFILE")
    m06_digest = _configured("M06_REAL_MODEL_PROFILE_SHA256")
    if m06_path is None:
        result["m06"] = {"state": "BLOCKED_CONFIGURATION", "missing": ["M06_REAL_MODEL_PROFILE"]}
        ready = False
    elif m06_digest is None:
        result["m06"] = {
            "state": "INVALID_CONFIGURATION",
            "missing": ["M06_REAL_MODEL_PROFILE_SHA256"],
        }
        invalid = True
    else:
        try:
            m06_profile = load_m06_runtime_profile(Path(m06_path), expected_digest=m06_digest)
            result["m06"] = {
                "state": "READY",
                "organization_id": m06_profile.organization_id,
                "profile_id": m06_profile.profile_id,
                "provider": m06_profile.provider,
                "modes": list(m06_profile.enabled_modes),
                "context_root": m06_profile.context_root,
                "policy_root": m06_profile.policy_root,
                "schema_root": m06_profile.schema_root,
                "calibration_root": m06_profile.calibration_root,
                "config_digest": m06_profile.config_digest,
            }
        except (OSError, ValueError, json.JSONDecodeError) as error:
            result["m06"] = {"state": "INVALID_CONFIGURATION", "reason": str(error)}
            invalid = True

    m07_path = _configured("M07_REAL_EMBEDDING_PROFILE")
    m07_digest = _configured("M07_REAL_EMBEDDING_PROFILE_SHA256")
    if m07_path is None:
        result["m07"] = {
            "state": "BLOCKED_CONFIGURATION",
            "missing": ["M07_REAL_EMBEDDING_PROFILE"],
        }
        ready = False
    elif m07_digest is None:
        result["m07"] = {
            "state": "INVALID_CONFIGURATION",
            "missing": ["M07_REAL_EMBEDDING_PROFILE_SHA256"],
        }
        invalid = True
    else:
        try:
            m07_profile = load_m07_runtime_profile(Path(m07_path), expected_digest=m07_digest)
            result["m07"] = {
                "state": "READY",
                "organization_id": m07_profile.organization_id,
                "profile_id": m07_profile.profile_id,
                "provider_id": m07_profile.provider_id,
                "profile_root": m07_profile.profile_root,
                "model_revision": m07_profile.model_revision,
                "model_digest": m07_profile.model_digest,
                "tokenizer_digest": m07_profile.tokenizer_digest,
                "runtime_digest": m07_profile.runtime_digest,
                "dimension": m07_profile.dimension,
                "config_digest": m07_profile.config_digest,
            }
        except (OSError, ValueError, json.JSONDecodeError) as error:
            result["m07"] = {"state": "INVALID_CONFIGURATION", "reason": str(error)}
            invalid = True
    if invalid:
        return result, 2
    return result, 0 if ready else 3


def main() -> int:
    result, exit_code = run_preflight()
    print(json.dumps(result, indent=2, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
