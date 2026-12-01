"""M01 step executor adapter for L2-M07."""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from typing import Any

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)

from .common import stable_uuid, success_status


class ChunkingEmbeddingStepExecutor:
    """Translate an M01 step command into an exact, role-bound M07 chunk step.

    The M01 command carries the predecessor artifacts (the asset's M04
    normalization batch and, for SEMANTIC_TEXT, its accepted-view M06 batch).
    M07 additionally pins the currently approved chunk policy and lexical
    analyzer profile, so the step input root covers exactly what produced the
    chunk set.
    """

    def __init__(
        self,
        runtime: Any,
        *,
        heartbeat: Callable[[ProcessingStepCommandV1], None] | None = None,
        heartbeat_interval_seconds: float = 60.0,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if getattr(runtime, "execute", None) is None or not callable(
            getattr(runtime, "pinned_inputs", None)
        ):
            raise ValueError("L2-M07-EXECUTION-NOT-COMPOSED")
        self.runtime = runtime
        self.heartbeat = heartbeat
        self.heartbeat_interval_seconds = heartbeat_interval_seconds
        self._monotonic = monotonic

    def _throttled_heartbeat(self, command: ProcessingStepCommandV1) -> Callable[[], None] | None:
        """Renew the M01 lease only when a step actually runs long.

        Every heartbeat is a durable M01 status write; most M07 steps finish in
        seconds, far inside the lease, so per-phase heartbeats only cost
        round trips.  A heartbeat is sent at most once per interval.
        """
        heartbeat = self.heartbeat
        if heartbeat is None:
            return None
        last = [self._monotonic()]

        def beat() -> None:
            now = self._monotonic()
            if now - last[0] >= self.heartbeat_interval_seconds:
                heartbeat(command)
                last[0] = now

        return beat

    def __call__(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import (
            ExactRefV1,
            InputRole,
            ModuleInputBundleV1,
            RoleBoundRefV1,
        )
        from data_platform.layer2_processing.m07_chunking_embedding.public.v1.common import (
            InputMode,
        )
        from data_platform.layer2_processing.m07_chunking_embedding.public.v1.pipeline import (
            M07ChunkStepCommandV1,
        )

        organization_id = command.context.organization_id
        by_kind = {item.artifact_kind: item for item in command.input_artifacts}
        normalization = by_kind.get("NORMALIZATION_BATCH")
        if normalization is None:
            raise ValueError("L2-M07-NORMALIZATION-INPUT-MISSING")
        pinned = self.runtime.pinned_inputs(organization_id)
        input_mode = InputMode(pinned["input_mode"])
        semantic = by_kind.get("SEMANTIC_BATCH")
        if input_mode == InputMode.SEMANTIC_TEXT and semantic is None:
            raise ValueError("L2-M07-SEMANTIC-INPUT-MISSING")
        inputs = [
            RoleBoundRefV1(
                role=InputRole.NORMALIZATION_BATCH,
                reference=ExactRefV1(
                    owner="L2-M04",
                    kind="NORMALIZATION_BATCH",
                    organization_id=organization_id,
                    object_id=str(normalization.artifact_id),
                    version=normalization.artifact_version,
                    schema_name="data-platform.l2.m04.normalization-batch",
                    schema_version="1.0",
                    checksum=normalization.checksum_sha256,
                ),
            )
        ]
        if semantic is not None and input_mode == InputMode.SEMANTIC_TEXT:
            inputs.append(
                RoleBoundRefV1(
                    role=InputRole.SEMANTIC_BATCH,
                    reference=ExactRefV1(
                        owner="L2-M06",
                        kind="SEMANTIC_BATCH",
                        organization_id=organization_id,
                        object_id=str(semantic.artifact_id),
                        version=semantic.artifact_version,
                        schema_name="data-platform.l2.m06.semantic-batch",
                        schema_version="1.0",
                        checksum=semantic.checksum_sha256,
                    ),
                )
            )
        inputs.extend(
            (
                RoleBoundRefV1(role=InputRole.CHUNK_POLICY, reference=pinned["chunk_policy_ref"]),
                RoleBoundRefV1(
                    role=InputRole.EMBEDDING_PROFILE, reference=pinned["embedding_profile_ref"]
                ),
            )
        )
        input_root = hashlib.sha256(
            json.dumps(
                [item.model_dump(mode="json") for item in inputs],
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        bundle = ModuleInputBundleV1(
            organization_id=organization_id,
            run_id=command.context.run_id,
            step_id=command.context.step_run_id,
            generation=0,
            snapshot_id=command.context.snapshot_id,
            inputs=tuple(inputs),
            context_root=None if semantic is None else semantic.checksum_sha256,
            policy_root=pinned["chunk_policy_ref"].checksum,
            input_root=input_root,
        )
        step = M07ChunkStepCommandV1(
            command_id=command.command_id,
            input_bundle=bundle,
            input_mode=input_mode,
            fencing_token=command.fencing_token,
            idempotency_key=command.idempotency_key,
            effect_key=command.semantic_effect_key,
            deadline_at=command.context.deadline_at,
        )
        result = self.runtime.execute(step, heartbeat=self._throttled_heartbeat(command))
        checkpoint_id = stable_uuid("m07-checkpoint", command.semantic_effect_key)
        return success_status(
            command,
            producer_module="L2-M07",
            checkpoint_id=checkpoint_id,
            checkpoint_checksum=hashlib.sha256(
                f"m07-terminal:{checkpoint_id}:{result.collection_root}".encode()
            ).hexdigest(),
            artifact_id=result.chunk_set_id,
            artifact_kind="CHUNK_SET",
            artifact_checksum=result.collection_root,
        )
