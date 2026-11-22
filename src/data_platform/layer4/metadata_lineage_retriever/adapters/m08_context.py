"""Map accepted M08 authorization DTOs without widening authority."""

from typing import Any

from ..domain.values import AuthorizedContext, VersionRef


def to_authorized_context(value: Any) -> AuthorizedContext:
    policy = value.policy
    policy_id = getattr(policy, "id", None) or policy.policy_id
    filters = value.filters
    mapped = {
        "ASSET": tuple(filters.asset_ids),
        "SOURCE": tuple(filters.source_ids),
        "DOCUMENT": tuple(filters.document_ids),
        "DOCUMENT_TYPE": tuple(filters.document_types or ()),
        "CLASSIFICATION": tuple(filters.classifications),
        "FIELD": tuple(filters.allowed_field_ids),
        "ROW_POLICY": filters.row_policy_checksum,
    }
    return AuthorizedContext(
        value.principal_id,
        value.organization_id,
        value.purpose_code,
        VersionRef(policy_id, policy.version, policy.checksum),
        tuple(value.permitted_scope_keys),
        mapped,
        tuple(value.obligation_codes),
    )


__all__ = ["to_authorized_context"]
