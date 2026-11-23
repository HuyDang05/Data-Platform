"""M06 metadata/lineage public-context adapter."""

from typing import Any, cast

from data_platform.layer4.metadata_lineage_retriever.public.v1.common import (
    AuthorizationContextV1 as M06Context,
)
from data_platform.layer4.metadata_lineage_retriever.public.v1.common import (
    AuthorizationFiltersV1,
    PolicyRefV1,
)

from ..public.v1 import AuthorizedQueryContextV1


def to_m06(context: AuthorizedQueryContextV1) -> M06Context:
    if len(context.obligation_ids) > 32 or len(context.row_rule_refs) > 1:
        raise ValueError("M06 cannot represent all mandatory authority")
    bare_checksum = context.policy_checksum.removeprefix("sha256:")
    filters = AuthorizationFiltersV1(
        asset_ids=context.asset_ids,
        source_ids=context.source_ids,
        classifications=cast(Any, context.classifications),
        allowed_field_ids=context.field_ids,
        row_policy_checksum=bare_checksum if context.row_rule_refs else None,
    )
    return M06Context(
        principal_id=context.principal_id,
        organization_id=context.organization_id,
        purpose_code=context.purpose,
        policy=PolicyRefV1(
            policy_id=context.policy_id,
            version=context.policy_revision,
            checksum=bare_checksum,
        ),
        permitted_scope_keys=context.scopes,
        filters=filters,
        obligation_codes=context.obligation_ids,
    )
