"""Translate the accepted M08-owned public authorization context."""

from ..domain.errors import PlannerError, ReasonCode
from ..domain.filters import FilterSet
from ..domain.values import VersionRef
from ..public.v1.planning import AuthorizedQueryContextV1, FilterSetV1


def to_filter_set(value: FilterSetV1) -> FilterSet:
    return FilterSet(
        scope_keys=frozenset(value.scope_keys),
        asset_ids=frozenset(value.asset_ids),
        source_ids=frozenset(value.source_ids),
        document_ids=frozenset(value.document_ids),
        document_types=frozenset(value.document_types),
        classifications=frozenset(value.classifications),
        allowed_field_ids=frozenset(value.allowed_field_ids),
        row_policy_checksum=value.row_policy_ref.checksum if value.row_policy_ref else None,
    )


def authorized_values(
    context: AuthorizedQueryContextV1, client_filters: FilterSetV1
) -> tuple[VersionRef, FilterSet, FilterSet]:
    if not context.principal_id or not context.purpose_code or not context.permitted_scope_keys:
        raise PlannerError(
            ReasonCode.POLICY_CONTEXT_UNUSABLE, "authorization context is incomplete", "L4_M08"
        )
    authorized = to_filter_set(context.filters)
    permitted = frozenset(context.permitted_scope_keys)
    if authorized.scope_keys and not authorized.scope_keys.issubset(permitted):
        raise PlannerError(
            ReasonCode.POLICY_CONTEXT_UNUSABLE,
            "authorized filters exceed permitted scopes",
            "L4_M08",
        )
    if not authorized.scope_keys:
        authorized = FilterSet(
            scope_keys=permitted,
            asset_ids=authorized.asset_ids,
            source_ids=authorized.source_ids,
            document_ids=authorized.document_ids,
            document_types=authorized.document_types,
            classifications=authorized.classifications,
            allowed_field_ids=authorized.allowed_field_ids,
            row_policy_checksum=authorized.row_policy_checksum,
        )
    policy = VersionRef(context.policy.id, context.policy.version, context.policy.checksum)
    return policy, authorized, to_filter_set(client_filters)


__all__ = ["authorized_values", "to_filter_set"]
