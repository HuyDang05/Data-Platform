"""M01 step executor adapter for L2-M06."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)

from .common import stable_uuid, success_status


class SemanticEnrichmentStepExecutor:
    """Translate an M01 step command into an exact, role-bound M06 RULE_ONLY step.

    The M01 command carries the predecessor artifacts (the asset's M04
    normalization batch and M05 entity-resolution batch).  M06 additionally
    pins the currently approved context, policy and schema bindings, so the
    step input root covers exactly the rules that produced its output.
    """

    _REGISTRY_ROLES = (
        ("context", "CONTEXT_SET"),
        ("policy", "POLICY_BUNDLE"),
        ("schema", "SCHEMA_ASSIGNMENT"),
    )

    def __init__(
        self,
        runtime: Any,
        registry: Any,
        *,
        ensure_registry: Callable[[str], None] | None = None,
        heartbeat: Callable[[ProcessingStepCommandV1], None] | None = None,
        mode: str = "RULE_ONLY",
        model_profile: Callable[[str], tuple[str, Any]] | None = None,
    ) -> None:
        if getattr(runtime, "execute", None) is None:
            raise ValueError("L2-M06-EXECUTION-NOT-COMPOSED")
        if mode != "RULE_ONLY" and model_profile is None:
            raise ValueError("L2-M06-MODEL-PROFILE-REQUIRED")
        self.runtime = runtime
        self.registry = registry
        self.ensure_registry = ensure_registry
        self.heartbeat = heartbeat
        self.mode = mode
        #: organization -> (profile checksum, ModelProfile) pinned for the step.
        self.model_profile = model_profile

    def __call__(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import (
            ExactRefV1,
            InputRole,
            ModuleInputBundleV1,
            RoleBoundRefV1,
        )
        from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
            SemanticExecutionMode,
            SemanticStepCommandV1,
        )

        organization_id = command.context.organization_id
        if self.ensure_registry is not None:
            self.ensure_registry(organization_id)
        by_kind = {item.artifact_kind: item for item in command.input_artifacts}
        normalization = by_kind.get("NORMALIZATION_BATCH")
        if normalization is None:
            raise ValueError("L2-M06-NORMALIZATION-INPUT-MISSING")
        entity_batch = by_kind.get("ENTITY_RESOLUTION_BATCH")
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
        if entity_batch is not None:
            inputs.append(
                RoleBoundRefV1(
                    role=InputRole.ENTITY_RESOLUTION_BATCH,
                    reference=ExactRefV1(
                        owner="L2-M05",
                        kind="ENTITY_RESOLUTION_BATCH",
                        organization_id=organization_id,
                        object_id=str(entity_batch.artifact_id),
                        version=entity_batch.artifact_version,
                        schema_name="data-platform.l2.m05.entity-resolution-batch",
                        schema_version="1.0",
                        checksum=entity_batch.checksum_sha256,
                    ),
                )
            )
        roots: dict[str, str] = {}
        for kind, role in self._REGISTRY_ROLES:
            binding = self.registry.current(kind, organization_id)
            if binding is None or binding.state != "APPROVED":
                raise ValueError("L2-M06-CONFIGURATION-NOT-APPROVED")
            roots[kind] = binding.checksum
            inputs.append(
                RoleBoundRefV1(
                    role=InputRole(role),
                    reference=ExactRefV1(
                        owner="L2-M06",
                        kind=role,
                        organization_id=organization_id,
                        object_id=binding.object_id[:128],
                        version=binding.version,
                        schema_name=f"data-platform.l2.m06.{kind}",
                        schema_version="1.0",
                        checksum=binding.checksum,
                    ),
                )
            )
        if self.mode != "RULE_ONLY" and self.model_profile is not None:
            profile_checksum, profile = self.model_profile(organization_id)
            self.registry.register_profile(profile_checksum, profile)
            inputs.append(
                RoleBoundRefV1(
                    role=InputRole.MODEL_PROFILE,
                    reference=ExactRefV1(
                        owner="L2-M06",
                        kind="MODEL_PROFILE",
                        organization_id=organization_id,
                        object_id=str(profile.profile_id)[:128],
                        version=1,
                        schema_name="data-platform.l2.m06.model-profile",
                        schema_version="1.0",
                        checksum=profile_checksum,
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
            context_root=roots["context"],
            policy_root=roots["policy"],
            input_root=input_root,
        )
        semantic_command = SemanticStepCommandV1(
            command_id=command.command_id,
            input_bundle=bundle,
            mode=SemanticExecutionMode(self.mode),
            fencing_token=command.fencing_token,
            idempotency_key=command.idempotency_key,
            effect_key=command.semantic_effect_key,
            deadline_at=command.context.deadline_at,
        )
        heartbeat = self.heartbeat
        result = self.runtime.execute(
            semantic_command,
            heartbeat=(None if heartbeat is None else (lambda: heartbeat(command))),
        )
        batch = result.batch
        checkpoint_id = stable_uuid("m06-checkpoint", command.semantic_effect_key)
        return success_status(
            command,
            producer_module="L2-M06",
            checkpoint_id=checkpoint_id,
            checkpoint_checksum=hashlib.sha256(
                f"m06-terminal:{checkpoint_id}:{batch.collection_root}".encode()
            ).hexdigest(),
            artifact_id=UUID(str(batch.batch_id)),
            artifact_kind="SEMANTIC_BATCH",
            artifact_checksum=batch.collection_root,
        )
