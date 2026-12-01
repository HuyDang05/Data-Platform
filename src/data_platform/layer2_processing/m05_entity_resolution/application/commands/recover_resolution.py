from data_platform.layer2_processing.m05_entity_resolution.domain import Checkpoint


class RecoverResolution:
    def __call__(self, checkpoint: Checkpoint | None) -> tuple[str, int]:
        return (
            ("WORK_MANIFEST", 0)
            if checkpoint is None
            else (checkpoint.kind, checkpoint.next_ordinal or 0)
        )
