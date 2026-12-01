from collections.abc import Mapping

from data_platform.layer2_processing.m05_entity_resolution.domain import (
    EntityResolutionError,
    ErrorCode,
    require_binding,
)


class ApplyReview:
    def __call__(
        self, expected_binding: str, outcome: Mapping[str, object], *, fatal_conflict: bool = False
    ) -> str:
        require_binding(str(outcome.get("binding", "")), expected_binding)
        if fatal_conflict and str(outcome.get("outcome", "")).startswith("APPROVE"):
            raise EntityResolutionError(ErrorCode.FATAL_CONFLICT)
        return str(outcome["outcome"])
