"""M02 public-context adapter."""

from typing import Any, cast

from data_platform.layer4.retrieval_planner.public.v1.common import VersionedRefV1
from data_platform.layer4.retrieval_planner.public.v1.planning import (
    AuthorizedQueryContextV1 as M02Context,
)
from data_platform.layer4.retrieval_planner.public.v1.planning import FilterSetV1

from ..public.v1 import AuthorizedQueryContextV1


def to_m02(context: AuthorizedQueryContextV1) -> M02Context:
    if len(context.obligation_ids) > 32 or len(context.row_rule_refs) > 1:
        raise ValueError("M02 cannot represent all mandatory authority")
    bare_checksum = context.policy_checksum.removeprefix("sha256:")
    row_ref = (
        VersionedRefV1(id=context.row_rule_refs[0], version=1, checksum=bare_checksum)
        if context.row_rule_refs
        else None
    )
    filters = FilterSetV1(
        scope_keys=context.scopes,
        asset_ids=context.asset_ids,
        source_ids=context.source_ids,
        classifications=cast(Any, context.classifications),
        allowed_field_ids=context.field_ids,
        row_policy_ref=row_ref,
    )
    return M02Context(
        principal_id=context.principal_id,
        organization_id=context.organization_id,
        purpose_code=context.purpose,
        policy=VersionedRefV1(
            id=context.policy_id, version=context.policy_revision, checksum=bare_checksum
        ),
        permitted_scope_keys=context.scopes,
        filters=filters,
        obligation_codes=context.obligation_ids,
    )
