from data_platform.layer2_processing.m08_quality_review.application.commands.evaluate_artifact_set import (
    evaluate,
)
from data_platform.layer2_processing.m08_quality_review.application.commands.manage_review_lease import (
    claim,
    release,
    renew,
)
from data_platform.layer2_processing.m08_quality_review.application.commands.reconcile_owner_effect import (
    reconcile as reconcile_owner_effect,
)
from data_platform.layer2_processing.m08_quality_review.application.commands.reconcile_publication import (
    reconcile as reconcile_publication,
)
from data_platform.layer2_processing.m08_quality_review.application.commands.submit_review_decision import (
    submit as submit_review_decision,
)
from data_platform.layer2_processing.m08_quality_review.application.commands.verify_critic_findings import (
    verify_findings,
)


class M08ServiceV1:
    evaluate = staticmethod(evaluate)
    verify_critic_findings = staticmethod(verify_findings)
    claim_review = staticmethod(claim)
    renew_review = staticmethod(renew)
    release_review = staticmethod(release)
    submit_review_decision = staticmethod(submit_review_decision)
    reconcile_owner_effect = staticmethod(reconcile_owner_effect)
    reconcile_publication = staticmethod(reconcile_publication)


__all__ = ["M08ServiceV1"]
