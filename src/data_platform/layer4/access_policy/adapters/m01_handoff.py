"""Safe M01 release/retry/deny handoff."""

from typing import Any

from ..public.v1 import PostEnforcementResultV1, RevalidationResultV1


def release_candidate(
    post: PostEnforcementResultV1, authority: RevalidationResultV1
) -> dict[str, Any] | None:
    if authority.outcome != "RELEASE":
        return None
    return post.transformed_output
