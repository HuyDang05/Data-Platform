import pytest
from tests.layer4.context_evidence_composer_support import request

from data_platform.layer4.context_evidence_composer import build_context_evidence_composer
from data_platform.layer4.context_evidence_composer.adapters.m08_post import post_handoff


def test_post_handoff_remains_disabled_until_accepted() -> None:
    context = build_context_evidence_composer(enabled=True).compose(request())
    with pytest.raises(RuntimeError):
        post_handoff(context)
    assert post_handoff(context, accepted=True) is context
