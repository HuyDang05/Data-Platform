import pytest
from tests.layer4.context_evidence_composer_support import request

from data_platform.layer4.context_evidence_composer import build_context_evidence_composer
from data_platform.layer4.context_evidence_composer.adapters.m08_post import post_handoff


def test_post_handoff_requires_concrete_consumer() -> None:
    context = build_context_evidence_composer(enabled=True).compose(request())
    with pytest.raises(RuntimeError):
        post_handoff(context)

    class Consumer:
        def enforce(self, value: object) -> object:
            return value

    assert post_handoff(context, consumer=Consumer()) is context
