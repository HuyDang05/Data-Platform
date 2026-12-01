from datetime import datetime

from data_platform.layer2_processing.m05_entity_resolution.domain import (
    EntityResolutionError,
    ErrorCode,
)


def authorize(
    organization_id: str,
    expected_organization_id: str,
    fencing_token: int,
    minimum_fence: int,
    deadline: datetime,
    now: datetime,
) -> None:
    if organization_id != expected_organization_id or fencing_token < minimum_fence:
        raise EntityResolutionError(ErrorCode.NOT_FOUND)
    if now >= deadline:
        raise EntityResolutionError(ErrorCode.DEADLINE_EXCEEDED, retryable=True)
