"""Lossless mapping from the server-owned M08 context to the curated read authority."""

from __future__ import annotations

from collections.abc import Mapping

from ..application.ports import PortAuthorization
from ..public.v1.retrieval import AuthorizationContextV1


def to_port_authorization(
    context: AuthorizationContextV1,
    *,
    roles: tuple[str, ...],
    data_scopes: tuple[str, ...],
    obligation_mapping: Mapping[str, str],
) -> PortAuthorization:
    missing = set(context.obligation_codes) - obligation_mapping.keys()
    if missing:
        raise ValueError("mandatory authorization obligation cannot be represented")
    if not roles or not context.principal_id or not context.purpose_code:
        raise ValueError("authorization context is incomplete")
    mapped = tuple(obligation_mapping[code] for code in context.obligation_codes)
    if len(mapped) != len(context.obligation_codes):
        raise ValueError("authorization obligation mapping is lossy")
    return PortAuthorization(
        principal_id=context.principal_id,
        roles=tuple(dict.fromkeys(roles)),
        data_scopes=tuple(dict.fromkeys(data_scopes)),
        purpose_code=context.purpose_code,
        policy_version=f"{context.policy.id}:{context.policy.version}:{context.policy.checksum}",
        obligation_codes=mapped,
    )


__all__ = ["to_port_authorization"]
