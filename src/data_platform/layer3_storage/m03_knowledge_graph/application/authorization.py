"""Fail-closed graph authorization policy."""

from data_platform.layer3_storage.m03_knowledge_graph.domain.errors import (
    GraphDomainError,
    GraphErrorCode,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.common import AuthorizationContextV1


def authorize_scope(context: AuthorizationContextV1, scope_key: str) -> None:
    if "GRAPH_READ" not in context.roles and "ADMIN" not in context.roles:
        raise GraphDomainError(GraphErrorCode.UNAUTHORIZED, "graph request is not authorized")
    if context.data_scopes and scope_key not in context.data_scopes:
        raise GraphDomainError(GraphErrorCode.UNAUTHORIZED, "graph request is not authorized")


__all__ = ["authorize_scope"]
