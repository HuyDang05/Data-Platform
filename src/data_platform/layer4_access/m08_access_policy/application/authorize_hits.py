"""Bounded hit authorization before M07."""

from ..domain.fingerprints import fingerprint
from ..domain.grants import GrantSet
from ..domain.hits import HitMetadata, authorize_hit
from ..public.v1 import AuthorizedQueryContextV1, HitDescriptorV1, HitPolicyDecisionV1


def authorize_hits(
    context: AuthorizedQueryContextV1, hits: tuple[HitDescriptorV1, ...]
) -> tuple[HitPolicyDecisionV1, ...]:
    if len(hits) > 500:
        raise ValueError("hit bound exceeded")
    grants = GrantSet(
        scopes=context.scopes,
        modes=context.modes,
        asset_ids=context.asset_ids,
        source_ids=context.source_ids,
        classifications=context.classifications,
        field_ids=context.field_ids,
        row_rule_refs=context.row_rule_refs,
        historical_access=context.historical_access,
    )
    decisions = []
    for hit in hits:
        metadata = HitMetadata(
            hit.hit_id,
            hit.organization_id,
            hit.scope,
            hit.manifest_id,
            hit.classification,
            hit.source_id,
            hit.asset_id,
            hit.field_ids,
            hit.context_fingerprint,
        )
        allowed, reason = authorize_hit(
            metadata,
            organization_id=context.organization_id,
            fingerprint=context.context_fingerprint,
            grants=grants,
            manifests=context.manifest_ids,
        )
        decisions.append(
            HitPolicyDecisionV1(
                request_id=context.request_id,
                attempt_id=context.attempt_id,
                context_fingerprint=context.context_fingerprint,
                hit_id=hit.hit_id,
                producer_id=hit.producer_id,
                descriptor_fingerprint=fingerprint(hit.model_dump(mode="json")),
                decision="ALLOW" if allowed else "DENY",
                reason_code=reason,
            )
        )
    return tuple(decisions)
