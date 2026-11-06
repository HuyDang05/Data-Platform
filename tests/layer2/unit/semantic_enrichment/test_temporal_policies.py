from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from data_platform.layer2.semantic_enrichment.domain.errors import SemanticDomainError
from data_platform.layer2.semantic_enrichment.domain.policies import (
    PolicyLifecycle,
    SemanticPolicy,
    select_policy,
)
from data_platform.layer2.semantic_enrichment.domain.temporal import (
    TimeInterval,
    elapsed_calendar_days,
)

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
SHA = "a" * 64


def test_t06_07_draft_excluded_and_approved_event_time_selected() -> None:
    event = datetime(2026, 11, 5, 9, tzinfo=TZ)
    interval = TimeInterval(datetime(2026, 1, 1, tzinfo=TZ))
    draft = SemanticPolicy("draft", 1, SHA, PolicyLifecycle.DRAFT, interval, 100)
    approved = SemanticPolicy("approved", 1, SHA, PolicyLifecycle.APPROVED, interval, 1)
    assert select_policy((draft, approved), event) == approved


def test_t06_07_equal_authority_overlap_fails_closed() -> None:
    event = datetime(2026, 11, 5, 9, tzinfo=TZ)
    interval = TimeInterval(datetime(2026, 1, 1, tzinfo=TZ))
    policies = (
        SemanticPolicy("p1", 1, SHA, PolicyLifecycle.APPROVED, interval, 1),
        SemanticPolicy("p2", 1, SHA, PolicyLifecycle.APPROVED, interval, 1),
    )
    with pytest.raises(SemanticDomainError, match="CONFLICTING_POLICY"):
        select_policy(policies, event)


def test_elapsed_days_uses_ho_chi_minh_calendar_dates() -> None:
    delivered = datetime(2026, 11, 1, 10, tzinfo=TZ)
    complaint = datetime(2026, 11, 5, 9, tzinfo=TZ)
    assert elapsed_calendar_days(delivered, complaint) == 4
