"""M01 ``PolicyPort`` over the real L4-M08 use cases and the owner policy file."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol

from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    DependencyUnavailable,
)
from data_platform.layer4_access.m01_unified_access.domain.requests import TrustedQueryContext
from data_platform.layer4_access.m01_unified_access.ports.policy import (
    AuthorizedContext,
    PostAuthorizedProjection,
)
from data_platform.layer4_access.m08_access_policy.application import (
    PreAuthorize,
    RevalidateAuthority,
)
from data_platform.layer4_access.m08_access_policy.application.enforce_post import enforce_post
from data_platform.layer4_access.m08_access_policy.application.pre_authorize import (
    PreAuthorizeRequest,
)
from data_platform.layer4_access.m08_access_policy.infrastructure import FilePolicyCatalog
from data_platform.layer4_access.m08_access_policy.public.v1 import (
    RedactionActionV1,
    TypedGrantSetV1,
    VerifiedPrincipalV1,
)

from .grant import RequestGrant

#: Normalized value kinds a policy obligation masks, and the obligation that governs each.
_MASKED_KINDS = {"EMAIL": "mask-email", "PHONE": "mask-phone"}
#: Mode names M01 accepts mapped to the policy grant modes they exercise.
_MODES = {
    "AUTO": ("STRUCTURED", "LINEAGE"),
    "STRUCTURED": ("STRUCTURED", "LINEAGE"),
    "LINEAGE": ("LINEAGE",),
    "LEXICAL": ("LEXICAL",),
    "DENSE": ("DENSE",),
    "HYBRID": ("LEXICAL", "DENSE"),
    "GRAPH": ("GRAPH",),
}
_M07_CONTRACT_CHECKSUM = "sha256:" + "0" * 64


class Clock(Protocol):
    def now(self) -> datetime: ...


class _NoPinnedAuthority:
    """CURRENT requests pin no manifest; head drift is revalidated by the head port."""

    async def observe_pins(
        self, organization_id: str, manifest_ids: tuple[str, ...]
    ) -> dict[str, str]:
        del organization_id
        return {manifest_id: "UNVERIFIABLE" for manifest_id in manifest_ids}


class FilePolicyPort:
    def __init__(self, catalog: FilePolicyCatalog, clock: Clock) -> None:
        self._catalog = catalog
        self._clock = clock
        self._pre = PreAuthorize(catalog, clock)
        self._revalidate = RevalidateAuthority(catalog, _NoPinnedAuthority(), clock)

    async def pre_authorize(self, context: TrustedQueryContext) -> AuthorizedContext:
        intent, principal = context.intent, context.principal
        now = self._clock.now()
        verified = VerifiedPrincipalV1(
            principal_id=principal.principal_id,
            organization_id=principal.organization_id,
            roles=principal.roles,
            scopes=principal.scopes,
            authentication_method="SERVER_VERIFIED",
            verified_at=now,
        )
        try:
            decision, authorized, _reason = await self._pre.execute(
                verified,
                PreAuthorizeRequest(
                    request_id=intent.request_id,
                    attempt_id=f"{intent.request_id}:0",
                    attempt_number=0,
                    organization_id=intent.organization_id,
                    purpose=intent.purpose,
                    requested_grants=TypedGrantSetV1(
                        scopes=intent.scopes, modes=_MODES.get(intent.mode, ())
                    ),
                    snapshot_mode="CURRENT",
                    manifest_ids=(),
                    deadline_at=intent.deadline,
                ),
            )
        except ValueError as error:  # out-of-contract identity or grant values
            raise AccessDenied("policy context could not be formed") from error
        if decision is None or authorized is None:
            raise AccessDenied("policy denied the request")
        if set(authorized.scopes) != set(intent.scopes):
            # Partially granted scopes would silently narrow the question: deny instead.
            raise AccessDenied("not every requested scope is granted")
        access = self._catalog.store_access
        grant = RequestGrant(
            principal=verified,
            context=authorized,
            store_roles=access.roles_for(principal.roles),
            store_purpose=access.store_purpose,
            correlation_id=intent.correlation_id,
        )
        return AuthorizedContext(
            decision_id=authorized.context_fingerprint,
            policy_id=authorized.policy_id,
            policy_version=str(authorized.policy_revision),
            policy_checksum=grant.policy_checksum,
            scopes=tuple(sorted(authorized.scopes)),
            opaque=grant,
        )

    async def post_authorize(
        self, context: AuthorizedContext, payload: dict[str, Any]
    ) -> PostAuthorizedProjection:
        grant = _grant(context)
        obligations = set(grant.context.obligation_ids)
        actions = tuple(_mask_actions(payload, obligations))
        result = enforce_post(
            request_id=grant.context.request_id,
            attempt_id=grant.context.attempt_id,
            context_fingerprint=grant.context.context_fingerprint,
            m07_contract_checksum=_M07_CONTRACT_CHECKSUM,
            targets={"response": payload},
            actions=actions,
        )
        transformed = result.transformed_output["response"]
        masked = tuple(sorted({item.pointer for item in result.action_receipts}))[:100]
        if isinstance(transformed, dict):
            # The response reports what was masked (GovernedKnowledgeResponseV1.masked_fields).
            transformed = {**transformed, "masked_fields": list(masked)}
        return PostAuthorizedProjection(payload=transformed, masked_fields=masked)

    async def revalidate(self, context: AuthorizedContext) -> None:
        grant = _grant(context)
        outcome = await self._revalidate.execute(grant.context)
        if outcome.outcome == "RELEASE":
            return
        if outcome.outcome == "RETRY_WHOLE_REQUEST":
            raise DependencyUnavailable("policy authority changed during the request")
        raise AccessDenied("policy authority no longer permits release")


def _grant(context: AuthorizedContext) -> RequestGrant:
    if not isinstance(context.opaque, RequestGrant):
        raise AccessDenied("authorized context was not issued by this policy port")
    return context.opaque


def _escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def _contact_kind(payload: dict[str, Any], key: str) -> str | None:
    """EMAIL/PHONE of a typed value: its own ``kind``, or a TEXT value under a contact field name.

    Layer 2 types top-level contact fields, but contact details nested in an object (``/buyer``
    entries such as ``email``/``phone``) arrive as plain TEXT; the field name still tells.
    """
    kind = payload.get("kind")
    if kind in _MASKED_KINDS:
        return str(kind)
    if kind != "TEXT":
        return None
    name = key.lstrip("/").rsplit("/", 1)[-1].lower()
    if name == "email" or name.endswith("_email"):
        return "EMAIL"
    if name == "phone" or name.endswith("_phone"):
        return "PHONE"
    return None


def _hint(payload: dict[str, Any], name: object, key: str) -> str:
    """Field name of a child: a typed ``value`` is named by its record field (``predicate``)."""
    if name == "value":
        return str(payload.get("predicate") or key)
    return str(name)


def _mask_actions(
    payload: Any, obligations: set[str], pointer: str = "", key: str = ""
) -> list[Any]:
    """MASK every VALID normalized e-mail/phone value whose obligation the policy imposes.

    A rendered ``statement`` beside a masked value repeats it in clear text, so it is masked in
    full too; the masked ``value`` (with ``predicate``) still carries the displayable answer.
    """
    actions: list[Any] = []
    if isinstance(payload, dict):
        statement = payload.get("statement")
        if isinstance(statement, str) and any(
            _mask_actions(value, obligations, "", _hint(payload, name, key))
            for name, value in payload.items()
            if name != "statement"
        ):
            actions.append(
                RedactionActionV1(
                    target_id="response",
                    pointer=f"{pointer}/statement",
                    action="MASK",
                    method_ref="full-mask-v1",
                    required=True,
                )
            )
        kind = _contact_kind(payload, key)
        obligation = _MASKED_KINDS.get(kind) if kind else None
        if obligation in obligations and isinstance(payload.get("value"), str):
            method = "last4-v1" if kind == "PHONE" else "full-mask-v1"
            actions.append(
                RedactionActionV1(
                    target_id="response",
                    pointer=f"{pointer}/value",
                    action="MASK",
                    method_ref=method,
                    required=True,
                )
            )
            return actions
        for name, value in payload.items():
            # A typed ``value`` is named by its record field (``predicate``), not by "value".
            actions.extend(
                _mask_actions(
                    value, obligations, f"{pointer}/{_escape(str(name))}", _hint(payload, name, key)
                )
            )
    elif isinstance(payload, list):
        for index, value in enumerate(payload):
            actions.extend(_mask_actions(value, obligations, f"{pointer}/{index}", key))
    return actions


__all__ = ["FilePolicyPort"]
