from data_platform.layer2.chunking_embedding.application.commands.recover_session import (
    recover_session,
)
from data_platform.layer2.chunking_embedding.domain.sessions import Checkpoint, ChunkSession


def test_uncertain_effect_is_reconciled_before_new_dispatch() -> None:
    session = ChunkSession("s", "i", "p", "e", 2).start(2)
    plan = recover_session(
        session, Checkpoint("EMBED", 1, 2, 2), fence=2, uncertain_effect_ids=("effect",)
    )
    assert not plan.dispatch_allowed
    assert plan.reconcile_effect_ids == ("effect",)
