from tests.layer4.access_policy_support import CHECKSUM, context

from data_platform.layer4.access_policy.application import authorize_hits
from data_platform.layer4.access_policy.public.v1 import HitDescriptorV1


def test_malformed_hit_is_denied_before_m07() -> None:
    hit = HitDescriptorV1(
        hit_id="h",
        producer_id="m03",
        organization_id="org-b",
        scope="orders",
        manifest_id="manifest-1",
        artifact_id="artifact",
        artifact_checksum=CHECKSUM,
        classification="INTERNAL",
        source_id="crm",
        asset_id="asset-orders",
        field_ids=("order_id",),
        context_fingerprint=CHECKSUM,
    )
    assert authorize_hits(context(), (hit,))[0].decision == "DENY"
