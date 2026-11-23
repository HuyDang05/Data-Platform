"""M03 public-context adapter."""

from typing import Any, cast

from data_platform.layer4.structured_retriever.public.v1.common import VersionedRefV1
from data_platform.layer4.structured_retriever.public.v1.retrieval import (
    AuthorizationContextV1 as M03Context,
)

from ..public.v1 import AuthorizedQueryContextV1


def to_m03(context: AuthorizedQueryContextV1) -> M03Context:
    if len(context.obligation_ids) > 32:
        raise ValueError("M03 obligation capacity exceeded")
    dimensions = tuple(
        name
        for name, values in (
            ("ASSET", context.asset_ids),
            ("SOURCE", context.source_ids),
            ("CLASSIFICATION", context.classifications),
            ("FIELD", context.field_ids),
            ("ROW", context.row_rule_refs),
        )
        if values
    )
    return M03Context(
        principal_id=context.principal_id,
        organization_id=context.organization_id,
        purpose_code=context.purpose,
        policy=VersionedRefV1(
            id=context.policy_id,
            version=str(context.policy_revision),
            checksum=context.policy_checksum.removeprefix("sha256:"),
        ),
        permitted_scope_keys=context.scopes,
        mandatory_filter_dimensions=cast(Any, dimensions),
        obligation_codes=context.obligation_ids,
    )
