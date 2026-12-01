from datetime import UTC, datetime, timedelta

import pytest

from data_platform.layer2_processing.m08_quality_review.domain.artifacts import (
    ArtifactEntry,
    ArtifactGroup,
)
from data_platform.layer2_processing.m08_quality_review.domain.effects import (
    OutcomeEffect,
    OwnerReceipt,
)
from data_platform.layer2_processing.m08_quality_review.domain.lifecycle import (
    ManifestHead,
    publish_allowed,
)
from data_platform.layer2_processing.m08_quality_review.domain.manifests import (
    ArtifactManifest,
    ManifestLifecycle,
)
from data_platform.layer2_processing.m08_quality_review.domain.partial import validate_partial
from data_platform.layer2_processing.m08_quality_review.domain.publication import (
    DesiredReceipt,
    DurableReceipt,
    PublicationIntent,
    verify_receipts,
)
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask
from data_platform.layer2_processing.m08_quality_review.domain.wait_sets import WaitSet

pytestmark = pytest.mark.e2e


def test_cp_l2_04_candidate_has_deterministic_review_to_publication_audit_chain() -> None:
    now = datetime(2026, 11, 6, tzinfo=UTC)
    task = ReviewTask("task", "target", 1, 4, "REVIEWER", now + timedelta(hours=72))
    terminal = task.claim("alice", "lease", now, 1).accept_decision(
        "APPROVE", "alice", "lease", now, 2, 1, 4
    )
    effect = OutcomeEffect("out", "target", "binding").reconcile(
        OwnerReceipt("out", "target", "target", "binding", "result", "APPLIED")
    )
    wait = WaitSet("wait", 1, frozenset({"task"}), frozenset({"out"}), frozenset({"quality"}))
    ready = wait.close("HUMAN", terminal.task_id).close("OWNER", effect.outcome_id)
    assert ready.reevaluation_ready

    entry = ArtifactEntry("asset", "artifact", 1, "RAW", "c" * 64, 4, "L2-M04", True)
    group = ArtifactGroup("RAW", True, True, (entry,))
    assert validate_partial((group,), (), False) == "COMPLETE"
    manifest = ArtifactManifest(
        "manifest",
        "logical",
        1,
        "org",
        "run",
        4,
        "scope",
        (group,),
        (),
        "report",
        "lineage",
        "COMPLETE",
    ).transition(ManifestLifecycle.COMMITTING)
    intent = PublicationIntent(
        "key", manifest.manifest_id, manifest.content_checksum, 0, now + timedelta(minutes=5)
    )
    desired = (DesiredReceipt("artifact", 1, "c" * 64, 4),)
    actual = (
        DurableReceipt("org", intent.publication_key, "manifest", "artifact", 1, "c" * 64, 4),
    )
    verify_receipts("org", intent.publication_key, "manifest", desired, actual)
    publish_allowed(4, manifest.generation, False)
    published = manifest.transition(ManifestLifecycle.PUBLISHED)
    head = ManifestHead("org", "scope", None).advance(published.manifest_id, 0)
    assert published.lifecycle == ManifestLifecycle.PUBLISHED
    assert head.manifest_id == "manifest"
