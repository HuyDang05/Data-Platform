"""Layer 5 facade over public M01 contracts and immutable Layer 2 references."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID, uuid4

from celery import Celery

from data_platform.layer2.cleaning_normalization.domain.errors import NormalizationError
from data_platform.layer2.cleaning_normalization.public.v1 import (
    MappingPolicyV1,
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceV1,
    NormalizationBatchResolveRequestV1,
    NormalizationPolicyV1,
)
from data_platform.layer2.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2.entity_resolution.public.v1 import (
    EntityResolutionBatchReadRequestV1,
    EntityResolutionPolicyV1,
    EntitySchemaAssignmentV1,
    GoldFixtureVersionV1,
    ResolutionPolicyRecordV1,
    ResolutionPolicyState,
    SegmentPromotionV1,
)
from data_platform.layer2.processing_workflow.composition import ProcessingWorkflowComposition
from data_platform.layer2.processing_workflow.domain.errors import WorkflowError
from data_platform.layer2.processing_workflow.public.v1 import (
    CorrelationV1,
    WorkflowControlCommandV1,
)
from data_platform.layer2.publication.composition import PublicationRuntime

from .application import GatewayService, GatewayUnavailable
from .layer2_capabilities import REASON_MESSAGES_VI
from .normalized_output_preview import (
    BatchSummary,
    decode_preview_cursor,
    encode_preview_cursor,
    project_output,
)

M01_QUEUE = "layer2.processing-workflow.v1"
#: Whole-batch M04 summaries are immutable per (organization, batch, root); keep
#: a small bounded cache so repeated views do not rescan every sealed page.
NORMALIZED_SUMMARY_CACHE_SIZE = 64
CONSUME_MANIFEST_TASK = "layer2.m01.consume_manifest"


class Layer2ManagementFacade:
    """Safe management projection; document/record bodies never cross this boundary."""

    def __init__(
        self,
        workflow: ProcessingWorkflowComposition,
        celery: Celery,
        layer1_gateway: GatewayService,
        *,
        runtime_status: dict[str, str] | None = None,
        runtime_readiness: dict[str, Any] | None = None,
        dispatch_run: Callable[[str, UUID], None] | None = None,
        normalization_resolver: Callable[[NormalizationBatchResolveRequestV1], Any] | None = None,
        normalized_page_reader: (
            Callable[[NormalizationBatchReadRequestV1], NormalizationBatchPageV1] | None
        ) = None,
        entity_batch_reader: Callable[[EntityResolutionBatchReadRequestV1], Any] | None = None,
        policy_registry: Any | None = None,
        resolution_policy_registry: Any | None = None,
        resolution_runtime: Any | None = None,
        publication_runtime: PublicationRuntime | None = None,
        environment_profile: str = "development",
        m07_reader: Any | None = None,
    ) -> None:
        self._workflow = workflow
        self._celery = celery
        self._layer1 = layer1_gateway
        self._runtime_status = runtime_status or {
            "L2-M01": "AVAILABLE",
            "L2-M02": "NOT_CONFIGURED",
            "L2-M03": "NOT_CONFIGURED",
            "L2-M04": "NOT_CONFIGURED",
            "L2-M05": "NOT_CONFIGURED",
            "L2-M06": "NOT_CONFIGURED",
            "L2-M07": "NOT_CONFIGURED",
            "L2-M08": "NOT_CONFIGURED",
        }
        self._runtime_readiness = runtime_readiness or {}
        self._dispatch_run = dispatch_run
        self._normalization_resolver = normalization_resolver
        self._normalized_page_reader = normalized_page_reader
        self._normalized_summaries: dict[tuple[str, str, str], dict[str, Any]] = {}
        self._entity_batch_reader = entity_batch_reader
        self._policy_registry = policy_registry
        self._resolution_policy_registry = resolution_policy_registry
        self._resolution_runtime = resolution_runtime
        self._publication = publication_runtime
        self._environment_profile = environment_profile
        self._m07_reader = m07_reader

    def m07_chunk_metadata(self, request: Any) -> dict[str, Any]:
        if self._m07_reader is None:
            raise GatewayUnavailable("L2_M07_RUNTIME_UNAVAILABLE", "M07 reader unavailable", 503)
        chunk = self._m07_reader.read_chunk(request)
        data = cast(dict[str, Any], chunk.model_dump(mode="json", exclude={"text"}))
        data.pop("vector", None)
        return data

    def m07_citation_metadata(self, request: Any) -> dict[str, Any]:
        if self._m07_reader is None:
            raise GatewayUnavailable("L2_M07_RUNTIME_UNAVAILABLE", "M07 reader unavailable", 503)
        return cast(
            dict[str, Any], self._m07_reader.resolve_citation(request).model_dump(mode="json")
        )

    def m07_embedding_status(self, request: Any) -> dict[str, Any]:
        if self._m07_reader is None:
            raise GatewayUnavailable("L2_M07_RUNTIME_UNAVAILABLE", "M07 reader unavailable", 503)
        descriptor = self._m07_reader.read_embedding_descriptor(request)
        return cast(
            dict[str, Any],
            descriptor.model_dump(
                mode="json", exclude={"vector_ref", "row_checksum", "vector_checksum"}
            ),
        )

    def capability_snapshot(self) -> dict[str, dict[str, Any]]:
        """Expose code/configuration/worker readiness without private owner state."""
        modules = {f"L2-M{number:02d}" for number in range(1, 9)}
        result: dict[str, dict[str, Any]] = {}
        for module in sorted(modules):
            state = self._runtime_status.get(module, "NOT_REGISTERED")
            readiness = self._runtime_readiness.get(module)
            configured = bool(getattr(readiness, "ready", state in {"AVAILABLE", "READY"}))
            result[module] = {
                "implemented": True,
                "enabled": state != "DISABLED",
                "configured": configured,
                "worker_ready": state in {"AVAILABLE", "READY"},
                "state": state,
                "blocking_reason": getattr(readiness, "reason", None),
                "required_action": getattr(readiness, "action", None),
            }
        return result

    def platform_health(self, organization_id: str) -> dict[str, Any]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        snapshot = self._publication.operations.snapshot(organization_id, self._environment_profile)
        snapshot["latest_backup"] = self._publication.catalog.latest_backup(organization_id)
        snapshot["module_runtime_status"] = dict(self._runtime_status)
        snapshot["module_runtime_readiness"] = {
            module: {
                "state": readiness.state,
                "reason": readiness.reason,
                "action": readiness.action,
            }
            for module, readiness in self._runtime_readiness.items()
        }
        return snapshot

    def publication_artifacts(
        self, organization_id: str, *, limit: int = 100
    ) -> list[dict[str, Any]]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        return [
            item.model_dump(mode="json")
            for item in self._publication.catalog.list(organization_id, limit=min(limit, 200))
        ]

    def reconcile_publication(
        self,
        organization_id: str,
        *,
        dry_run: bool,
        limit: int = 200,
        actor_id: str = "system",
        idempotency_key: str = "dry-run",
    ) -> list[dict[str, Any]]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        result = list(
            self._publication.operations.reconcile(
                organization_id, dry_run=dry_run, limit=max(1, min(limit, 200))
            )
        )
        if not dry_run:
            self._publication.catalog.record_operation(
                organization_id,
                idempotency_key,
                actor_id,
                "RECONCILIATION_RECORD",
                {"anomaly_count": len(result)},
            )
        return result

    def create_publication_backup(
        self, organization_id: str, *, actor_id: str, idempotency_key: str
    ) -> dict[str, Any]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        result = self._publication.backups.create_manifest(organization_id)
        self._publication.catalog.record_operation(
            organization_id, idempotency_key, actor_id, "BACKUP_MANIFEST_CREATE", result
        )
        return result

    def run_restore_drill(
        self,
        organization_id: str,
        backup_id: str,
        *,
        actor_id: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        try:
            result = self._publication.backups.restore_drill(organization_id, backup_id)
            self._publication.catalog.record_operation(
                organization_id, idempotency_key, actor_id, "RESTORE_DRILL", result
            )
            return result
        except ValueError as error:
            raise GatewayUnavailable("L2_RESTORE_DRILL_FAILED", str(error), 422) from error

    @staticmethod
    def _safe_projection(value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return value
        if hasattr(value, "model_dump"):
            return cast(dict[str, Any], value.model_dump(mode="json"))
        raise GatewayUnavailable(
            "L2_M05_PROJECTION_INVALID", "entity-resolution projection is invalid", 500
        )

    def resolution_policies(self, organization_id: str) -> list[dict[str, Any]]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]], self._resolution_policy_registry.list_policies(organization_id)
        )

    def create_resolution_policy(
        self, organization_id: str, payload: dict[str, Any], actor_id: str
    ) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            policy = EntityResolutionPolicyV1.model_validate(payload.get("policy", {}))
            record_payload = {
                **dict(payload.get("record", {})),
                "policy_id": policy.policy_id,
                "policy_version": policy.policy_version,
                "policy_checksum": policy.policy_checksum,
                "created_by": actor_id,
            }
            record = ResolutionPolicyRecordV1.model_validate(record_payload)
            if record.state != ResolutionPolicyState.DRAFT:
                raise ValueError("new policy versions must begin in DRAFT")
            self._resolution_policy_registry.register_policy(organization_id, record, policy)
        except ValueError as error:
            raise GatewayUnavailable("L2_M05_POLICY_INVALID", str(error), 422) from error
        return record.identity

    def resolution_policy_versions(
        self, organization_id: str, policy_id: str
    ) -> list[dict[str, Any]]:
        return [
            item
            for item in self.resolution_policies(organization_id)
            if item.get("policy_id") == policy_id
        ]

    def activate_resolution_policy(
        self, organization_id: str, policy_id: str, policy_version: str
    ) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            record = self._resolution_policy_registry.activate_policy(
                organization_id, policy_id, policy_version
            )
        except ValueError as error:
            raise GatewayUnavailable(
                "L2_M05_POLICY_ACTIVATION_REJECTED", str(error), 422
            ) from error
        return str(record.identity)

    def resolution_assignments(self, organization_id: str) -> list[dict[str, Any]]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]], self._resolution_policy_registry.list_assignments(organization_id)
        )

    def create_resolution_assignment(self, organization_id: str, payload: dict[str, Any]) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            assignment = EntitySchemaAssignmentV1.model_validate(payload)
            self._resolution_policy_registry.register_schema_assignment(organization_id, assignment)
        except ValueError as error:
            raise GatewayUnavailable("L2_M05_ASSIGNMENT_INVALID", str(error), 422) from error
        return assignment.assignment_id

    def resolution_promotions(self, organization_id: str) -> list[dict[str, Any]]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]], self._resolution_policy_registry.list_promotions(organization_id)
        )

    def resolution_gold_fixtures(self, organization_id: str) -> list[dict[str, Any]]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]],
            self._resolution_policy_registry.list_gold_fixtures(organization_id),
        )

    def create_resolution_gold_fixture(self, organization_id: str, payload: dict[str, Any]) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            fixture = GoldFixtureVersionV1.model_validate(payload.get("fixture", {}))
            labels = dict(payload.get("labels", {}))
            self._resolution_policy_registry.register_gold_fixture(organization_id, fixture, labels)
        except ValueError as error:
            raise GatewayUnavailable("L2_M05_GOLD_FIXTURE_INVALID", str(error), 422) from error
        return fixture.fixture_checksum

    def promote_resolution_segment(
        self, organization_id: str, payload: dict[str, Any], operator_id: str
    ) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            promotion = SegmentPromotionV1.model_validate({**payload, "operator_id": operator_id})
            self._resolution_policy_registry.promote(organization_id, promotion)
        except ValueError as error:
            raise GatewayUnavailable("L2_M05_PROMOTION_REJECTED", str(error), 422) from error
        return promotion.promotion_id

    def evaluate_resolution_policy(
        self, organization_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            evaluation = self._resolution_policy_registry.evaluate_policy(organization_id, payload)
        except (KeyError, ValueError) as error:
            raise GatewayUnavailable("L2_M05_EVALUATION_REJECTED", str(error), 422) from error
        return self._safe_projection(evaluation)

    def resolution_collection(
        self, organization_id: str, collection: str, *, limit: int = 200
    ) -> list[dict[str, Any]]:
        allowed = {
            "members",
            "candidates",
            "features",
            "decisions",
            "review_requirements",
            "snapshots",
            "relations",
            "transitions",
            "evaluations",
        }
        if collection not in allowed or self._resolution_runtime is None:
            raise GatewayUnavailable(
                "L2_M05_RUNTIME_UNAVAILABLE", "entity-resolution runtime unavailable"
            )
        with self._resolution_runtime.uow_factory() as uow:
            values = uow.store.list_collection(collection, organization_id, limit=limit)
        return [self._safe_projection(value) for value in values]

    def resolution_candidate(self, organization_id: str, candidate_id: str) -> dict[str, Any]:
        if self._resolution_runtime is None:
            raise GatewayUnavailable(
                "L2_M05_RUNTIME_UNAVAILABLE", "entity-resolution runtime unavailable"
            )
        with self._resolution_runtime.uow_factory() as uow:
            head = uow.store.get("candidate_pair_heads", organization_id, candidate_id)
            candidate = (
                uow.store.get(
                    "candidates",
                    organization_id,
                    f"{candidate_id}:{head['candidate_version']}",
                )
                if isinstance(head, dict)
                else None
            )
            vectors = uow.store.list_collection("features", organization_id, limit=500)
            decisions = uow.store.list_collection("decisions", organization_id, limit=500)
            requirements = uow.store.list_collection(
                "review_requirements", organization_id, limit=500
            )
        if candidate is None:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "candidate was not found", 404)
        projected = self._safe_projection(candidate)
        version = projected.get("candidate_version")

        def matches(value: Any) -> bool:
            item = self._safe_projection(value)
            return (
                item.get("candidate_id") == candidate_id
                and item.get("candidate_version") == version
            )

        vector = next((self._safe_projection(item) for item in vectors if matches(item)), None)
        decision = next((self._safe_projection(item) for item in decisions if matches(item)), None)
        requirement = next(
            (self._safe_projection(item) for item in requirements if matches(item)), None
        )
        member_ids = [
            projected.get("left_member_version_id"),
            projected.get("right_member_version_id"),
        ]
        with self._resolution_runtime.uow_factory() as uow:
            member_summaries = [
                self._safe_projection(item)
                for member_id in member_ids
                if member_id
                and (item := uow.store.get("member_profiles", organization_id, str(member_id)))
                is not None
            ]
        return {
            **projected,
            "feature_vector": vector,
            "decision": decision,
            "review_requirement": requirement,
            "member_summaries": member_summaries,
        }

    def normalization_policies(self, organization_id: str) -> list[dict[str, Any]]:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(list[dict[str, Any]], self._policy_registry.list_policies(organization_id))

    def create_normalization_policy(
        self,
        organization_id: str,
        kind: str,
        payload: dict[str, Any],
        actor_id: str,
        change_reason: str,
    ) -> None:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        if kind == "NORMALIZATION":
            policy: NormalizationPolicyV1 | MappingPolicyV1 = NormalizationPolicyV1.model_validate(
                payload
            )
        elif kind == "MAPPING":
            policy = MappingPolicyV1.model_validate(payload)
        else:
            raise GatewayUnavailable("L2_M04_POLICY_KIND_INVALID", "invalid policy kind", 422)
        self._policy_registry.create_draft(
            organization_id,
            kind,
            policy,
            created_by=actor_id,
            change_reason=change_reason,
        )

    def normalization_assignments(self, organization_id: str) -> list[dict[str, Any]]:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(list[dict[str, Any]], self._policy_registry.list_assignments(organization_id))

    def normalization_baselines(self, organization_id: str) -> list[dict[str, Any]]:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(list[dict[str, Any]], self._policy_registry.list_baselines(organization_id))

    def normalization_observations(
        self,
        organization_id: str,
        *,
        cursor: str | None = None,
        limit: int = 50,
        run_id: str | None = None,
        source_id: str | None = None,
        asset_id: str | None = None,
        severity: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            return cast(
                tuple[list[dict[str, Any]], str | None],
                self._policy_registry.list_observations(
                    organization_id,
                    cursor=cursor,
                    limit=limit,
                    run_id=run_id,
                    source_id=source_id,
                    asset_id=asset_id,
                    severity=severity,
                ),
            )
        except ValueError as error:
            if str(error) == "L2-M04-OBSERVATION-CURSOR-INVALID":
                raise GatewayUnavailable(
                    "L2_M04_OBSERVATION_CURSOR_INVALID", "invalid observation cursor", 422
                ) from error
            raise

    def normalization_duplicate_groups(self, organization_id: str) -> list[dict[str, Any]]:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]], self._policy_registry.list_duplicate_groups(organization_id)
        )

    def _locate_normalization_artifact(
        self, organization_id: str, run_id: str, artifact_id: str
    ) -> tuple[ImmutableArtifactReferenceV1, dict[str, Any]]:
        """Find one M04 output artifact owned by a step of ``run_id``."""
        try:
            run_uuid = UUID(run_id)
            artifact_uuid = UUID(artifact_id)
        except ValueError as error:
            raise GatewayUnavailable(
                "MANAGEMENT_NOT_FOUND", "M04 output artifact was not found", 404
            ) from error
        with self._workflow.uow_factory() as uow:
            run = uow.store.get_run(organization_id, run_uuid)
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                raise GatewayUnavailable(
                    "MANAGEMENT_DEPENDENCY_FAILED", "workflow snapshot is unavailable", 503
                )
            nodes = {node.node_key: node for node in snapshot.nodes}
            assets = {asset.asset_id: asset for asset in snapshot.assets}
            for step in uow.store.list_steps(organization_id, run.run_id):
                node = nodes.get(step.node_key)
                if node is None or node.target_module != "L2-M04":
                    continue
                for artifact in step.output_artifacts:
                    if artifact.artifact_id != artifact_uuid:
                        continue
                    context = self._asset_context(organization_id, snapshot).get(
                        node.asset_id, {}
                    )
                    asset = assets.get(node.asset_id)
                    return artifact, {
                        "run_id": str(run.run_id),
                        "step_run_id": str(step.step_run_id),
                        "asset_id": node.asset_id,
                        "asset_display_name": context.get("display_name", node.asset_id),
                        "source_display_name": context.get("source_display_name"),
                        "data_kind": None if asset is None else asset.data_kind,
                        "artifact_id": str(artifact.artifact_id),
                        "artifact_checksum": artifact.checksum_sha256,
                    }
        raise GatewayUnavailable(
            "MANAGEMENT_NOT_FOUND", "M04 output artifact was not found in this run", 404
        )

    def _normalization_reference(
        self, organization_id: str, artifact: ImmutableArtifactReferenceV1
    ) -> NormalizationBatchReferenceV1:
        if self._normalization_resolver is None or self._normalized_page_reader is None:
            raise GatewayUnavailable(
                "L2_M04_OUTPUT_READER_UNAVAILABLE", "M04 output reader unavailable", 503
            )
        if artifact.artifact_kind != "NORMALIZATION_BATCH":
            raise GatewayUnavailable(
                "L2_M04_OUTPUT_KIND_INVALID", "artifact is not an M04 normalization batch", 422
            )
        try:
            return cast(
                NormalizationBatchReferenceV1,
                self._normalization_resolver(
                    NormalizationBatchResolveRequestV1(
                        organization_id=organization_id, artifact=artifact
                    )
                ),
            )
        except (NormalizationError, ValueError) as error:
            raise GatewayUnavailable(
                "L2_M04_OUTPUT_NOT_FOUND", "M04 normalized batch is not sealed", 404
            ) from error

    def _read_normalized_page(
        self,
        organization_id: str,
        reference: NormalizationBatchReferenceV1,
        page_cursor: str | None,
    ) -> NormalizationBatchPageV1:
        reader = self._normalized_page_reader
        if reader is None:
            raise GatewayUnavailable(
                "L2_M04_OUTPUT_READER_UNAVAILABLE", "M04 output reader unavailable", 503
            )
        try:
            return reader(
                NormalizationBatchReadRequestV1(
                    organization_id=organization_id,
                    consumer_module="L5-MANAGEMENT",
                    batch_id=reference.batch_id,
                    root_checksum=reference.root_checksum,
                    cursor=page_cursor,
                    page_size=500,
                )
            )
        except (NormalizationError, ValueError) as error:
            raise GatewayUnavailable(
                "L2_M04_OUTPUT_NOT_FOUND", "M04 normalized page was not found", 404
            ) from error

    @staticmethod
    def _batch_header(reference: NormalizationBatchReferenceV1) -> dict[str, Any]:
        return {
            "batch_id": str(reference.batch_id),
            "output_kind": str(reference.output_kind),
            "output_count": reference.output_count,
            "root_checksum": reference.root_checksum,
        }

    def normalized_output_page(
        self,
        organization_id: str,
        run_id: str,
        artifact_id: str,
        *,
        cursor: str | None,
        limit: int,
    ) -> dict[str, Any]:
        """Return a window of verbatim M04 outputs from one sealed batch."""
        artifact, context = self._locate_normalization_artifact(
            organization_id, run_id, artifact_id
        )
        reference = self._normalization_reference(organization_id, artifact)
        page_cursor, offset, position = decode_preview_cursor(cursor)
        page = self._read_normalized_page(organization_id, reference, page_cursor)
        if offset > len(page.outputs):
            raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422)
        selected = page.outputs[offset : offset + limit]
        end = offset + len(selected)
        next_position = position + len(selected)
        next_cursor: str | None = None
        if end < len(page.outputs):
            next_cursor = encode_preview_cursor(page_cursor, end, next_position)
        elif page.next_cursor is not None:
            next_cursor = encode_preview_cursor(page.next_cursor, 0, next_position)
        return {
            **context,
            **self._batch_header(reference),
            "position_start": position,
            "items": [
                project_output(item, position + index) for index, item in enumerate(selected)
            ],
            "next_cursor": next_cursor,
        }

    def normalized_output_summary(
        self, organization_id: str, run_id: str, artifact_id: str
    ) -> dict[str, Any]:
        """Scan every sealed page of one M04 batch and aggregate field states."""
        artifact, context = self._locate_normalization_artifact(
            organization_id, run_id, artifact_id
        )
        reference = self._normalization_reference(organization_id, artifact)
        key = (organization_id, str(reference.batch_id), reference.root_checksum)
        summary = self._normalized_summaries.get(key)
        if summary is None:
            accumulator = BatchSummary()
            page_cursor: str | None = None
            while True:
                page = self._read_normalized_page(organization_id, reference, page_cursor)
                for output in page.outputs:
                    accumulator.add(output)
                page_cursor = page.next_cursor
                if page_cursor is None:
                    break
            summary = accumulator.as_dict()
            if len(self._normalized_summaries) >= NORMALIZED_SUMMARY_CACHE_SIZE:
                self._normalized_summaries.pop(next(iter(self._normalized_summaries)))
            self._normalized_summaries[key] = summary
        return {**context, **self._batch_header(reference), **summary}

    def activate_normalization_policy(
        self, organization_id: str, kind: str, policy_id: str, version: str
    ) -> None:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        self._policy_registry.activate(organization_id, kind, policy_id, version)

    def assign_normalization_policy(self, organization_id: str, assignment: dict[str, str]) -> str:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(str, self._policy_registry.assign(organization_id, **assignment))

    def decide_normalization_baseline(
        self, organization_id: str, baseline_id: str, action: str
    ) -> None:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        self._policy_registry.decide_baseline(organization_id, baseline_id, action)

    def overview(self, organization_id: str) -> dict[str, Any]:
        runs, _ = self.runs(organization_id, limit=200)
        current = [item for item in runs if item["is_latest_attempt"]]
        states = [str(item["state"]) for item in current]
        current_outputs = [item for item in current if item["state"] == "SUCCEEDED"]
        quarantined_assets = sum(int(item["quarantined_asset_count"]) for item in current)
        attention = [
            {
                "kind": "FAILED_RUN",
                "run_id": item["run_id"],
                "source_display_name": item["source_display_name"],
                "message": "Attempt hiện hành đã kết thúc do lỗi.",
            }
            for item in current
            if item["state"] == "FAILED"
        ]
        if quarantined_assets:
            attention.append(
                {
                    "kind": "QUARANTINED_ASSET",
                    "count": quarantined_assets,
                    "message": "Có nhánh asset đã được cách ly an toàn.",
                }
            )
        return {
            "total_runs": len(current),
            "total_attempts": len(runs),
            "running_runs": sum(state in {"PLANNED", "RUNNING"} for state in states),
            "failed_runs": states.count("FAILED"),
            "completed_m01_m05_runs": states.count("SUCCEEDED"),
            "processed_assets": sum(int(item["asset_count"]) for item in current_outputs),
            "normalized_outputs": sum(int(item["normalized_outputs"]) for item in current_outputs),
            "entity_outputs": sum(int(item["entity_outputs"]) for item in current_outputs),
            "needs_review": sum(int(item["needs_review"]) for item in current_outputs),
            "quarantined_assets": quarantined_assets,
            "attention": attention,
            "runtime": self._runtime_status,
            "completion_label": "Ho\u00e0n th\u00e0nh ph\u1ea1m vi M01\u2013M05",
        }

    def semantic_artifacts(
        self, organization_id: str, *, limit: int = 100
    ) -> list[dict[str, Any]]:
        """Return the safe M06 collection projection.

        The production profile does not enable M06 until its owner runtime is
        configured.  An unavailable optional stage therefore has no
        authoritative artifacts; it is an empty collection, not a failed
        management request.
        """
        del organization_id, limit
        return []

    def chunk_artifacts(
        self, organization_id: str, *, limit: int = 100
    ) -> list[dict[str, Any]]:
        """Return the safe M07 collection projection without raw vectors."""
        del organization_id, limit
        return []

    def runs(
        self, organization_id: str, *, cursor: str | None = None, limit: int = 50
    ) -> tuple[list[dict[str, Any]], str | None]:
        page = self._workflow.read_runs(organization_id, cursor=cursor, limit=limit)
        runs: tuple[Any, ...] = tuple(page.items)
        if not runs:
            return [], page.next_cursor
        with self._workflow.uow_factory() as uow:
            snapshots = uow.store.get_snapshots(
                organization_id, tuple({item.snapshot_id for item in runs})
            )
            steps_by_run = uow.store.list_steps_for_runs(
                organization_id, tuple(item.run_id for item in runs)
            )
            source_cache: dict[str, dict[str, Any]] = {}
            items = [
                self._run_projection(
                    organization_id,
                    item,
                    uow=uow,
                    snapshots=snapshots,
                    steps_by_run=steps_by_run,
                    source_cache=source_cache,
                )
                for item in runs
            ]
        return self._annotate_lineages(items), page.next_cursor

    def entity_resolution_readiness(self, organization_id: str) -> dict[str, Any]:
        """Project current source runs that may participate in one M05 cohort."""
        projected, _ = self.runs(organization_id, limit=200)
        latest = [item for item in projected if item.get("is_latest_attempt", True)]
        items: list[dict[str, Any]] = []
        with self._workflow.uow_factory() as uow:
            for item in latest:
                run_id = UUID(str(item["run_id"]))
                run = uow.store.get_run(organization_id, run_id)
                if run is None:
                    continue
                snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
                if snapshot is None:
                    continue
                nodes = {node.node_key: node for node in snapshot.nodes}
                steps = {
                    step.node_key: step
                    for step in uow.store.list_steps(organization_id, run_id)
                }
                m04 = [steps[key] for key, node in nodes.items() if node.target_module == "L2-M04"]
                m05 = [steps[key] for key, node in nodes.items() if node.target_module == "L2-M05"]
                legacy = bool(m05) and any(
                    nodes[step.node_key].activation_mode != "MANUAL" for step in m05
                )
                failed = sum(
                    step.state in {"FAILED", "QUARANTINED", "BLOCKED", "CANCELLED"}
                    for step in m04
                )
                m04_succeeded = sum(step.state == "SUCCEEDED" for step in m04)
                m05_started = sum(step.state != "PENDING" for step in m05)
                ready = (
                    bool(m04)
                    and bool(m05)
                    and not legacy
                    and run.state == "RUNNING"
                    and m04_succeeded == len(m04)
                )
                if legacy:
                    reason = "LEGACY_RUN_RESTART_REQUIRED"
                elif failed:
                    reason = "NORMALIZATION_FAILED"
                elif run.state != "RUNNING":
                    reason = "RUN_NOT_ACTIVE"
                elif m04_succeeded != len(m04):
                    reason = "NORMALIZATION_INCOMPLETE"
                elif m05_started:
                    reason = "ENTITY_RESOLUTION_STARTED"
                else:
                    reason = None
                items.append(
                    {
                        "run_id": str(run_id),
                        "source_id": item.get("source_id"),
                        "source_display_name": item.get("source_display_name")
                        or item.get("source_id"),
                        "manifest_id": item.get("manifest_id"),
                        "manifest_version": item.get("manifest_version"),
                        "run_state": run.state,
                        "m04_total": len(m04),
                        "m04_succeeded": m04_succeeded,
                        "m04_failed": failed,
                        "m05_total": len(m05),
                        "m05_started": m05_started,
                        "ready": ready and not m05_started,
                        "blocking_reason": reason,
                    }
                )
        return {
            "items": items,
            "minimum_sources": 2,
            "ready_sources": sum(bool(item["ready"]) for item in items),
        }

    def start_entity_resolution(
        self,
        organization_id: str,
        run_ids: tuple[str, ...],
    ) -> dict[str, Any]:
        try:
            outcome = self._workflow.start_entity_resolution(
                organization_id, tuple(UUID(item) for item in run_ids)
            )
        except (ValueError, WorkflowError) as exc:
            code = exc.code if isinstance(exc, WorkflowError) else "L2-M05-INVALID-RUN-ID"
            raise GatewayUnavailable(code, str(code), 422) from exc
        if self._dispatch_run is not None:
            # The application use case has already created M05 intents.  This callback
            # flushes the durable outbox; its ordinary dispatch pass cannot reopen the gate.
            for run_id in outcome.run_ids:
                self._dispatch_run(organization_id, run_id)
        return {
            "cohort_id": outcome.cohort_id,
            "run_ids": [str(item) for item in outcome.run_ids],
            "dispatched_steps": outcome.dispatched_steps,
            "outcome": outcome.outcome,
        }

    def run(self, organization_id: str, run_id: str) -> dict[str, Any]:
        with self._workflow.uow_factory() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            lineage_runs = uow.store.list_lineage(organization_id, run.root_run_id)
            snapshots = uow.store.get_snapshots(
                organization_id, tuple({item.snapshot_id for item in lineage_runs})
            )
            steps_by_run = uow.store.list_steps_for_runs(
                organization_id, tuple(item.run_id for item in lineage_runs)
            )
            source_cache: dict[str, dict[str, Any]] = {}
            lineage = self._annotate_lineages(
                [
                    self._run_projection(
                        organization_id,
                        item,
                        uow=uow,
                        snapshots=snapshots,
                        steps_by_run=steps_by_run,
                        source_cache=source_cache,
                    )
                    for item in lineage_runs
                ]
            )
        return next(item for item in lineage if item["run_id"] == run_id)

    def steps(
        self,
        organization_id: str,
        run_id: str,
        *,
        include_outputs: bool = True,
    ) -> list[dict[str, Any]]:
        with self._workflow.uow_factory() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                raise GatewayUnavailable(
                    "MANAGEMENT_DEPENDENCY_FAILED", "workflow snapshot is unavailable", 503
                )
            nodes = {node.node_key: node for node in snapshot.nodes}
            steps = uow.store.list_steps(organization_id, run.run_id)
            step_by_node = {step.node_key: step for step in steps}
            predecessors: dict[str, list[str]] = defaultdict(list)
            for edge in snapshot.edges:
                predecessors[edge.successor].append(edge.predecessor)
            asset_context = self._asset_context(organization_id, snapshot)
            projected: list[dict[str, Any]] = []
            for step in steps:
                node = nodes[step.node_key]
                upstream = [
                    artifact
                    for predecessor in predecessors.get(step.node_key, [])
                    for artifact in step_by_node[predecessor].output_artifacts
                ]
                outputs = (
                    [
                        self._artifact_projection(
                            organization_id,
                            artifact,
                            run_id=str(run.run_id),
                            manifest_id=str(snapshot.read_reference.manifest_id),
                            manifest_version=snapshot.read_reference.manifest_version,
                            asset_id=node.asset_id,
                            asset_display_name=asset_context[node.asset_id]["display_name"],
                            module_owner=node.target_module,
                            step_run_id=str(step.step_run_id),
                            upstream=upstream,
                        )
                        for artifact in step.output_artifacts
                    ]
                    if include_outputs
                    else []
                )
                projected.append(
                    {
                        "step_run_id": str(step.step_run_id),
                        "node_key": step.node_key,
                        "asset_id": node.asset_id,
                        "asset_display_name": asset_context[node.asset_id]["display_name"],
                        "module_owner": node.target_module,
                        "operation": node.operation,
                        "activation_mode": node.activation_mode,
                        "pipeline_order": self._pipeline_order(node.target_module),
                        "state": step.state,
                        "attempt": step.attempt,
                        "fencing_token": step.fencing_token,
                        "checkpoint_reference_id": (
                            str(step.checkpoint_reference_id)
                            if step.checkpoint_reference_id
                            else None
                        ),
                        "effect_receipt_id": step.effect_receipt_id,
                        "output_count": len(step.output_artifacts),
                        "outputs": outputs,
                        "dependency_node_keys": sorted(predecessors.get(step.node_key, [])),
                        "safe_error_code": getattr(step, "terminal_reason_code", None),
                        "safe_error_message": REASON_MESSAGES_VI.get(
                            str(getattr(step, "terminal_reason_code", "")),
                            getattr(step, "terminal_reason_code", None),
                        ),
                        "blocked_by_step_run_id": (
                            str(getattr(step, "blocked_by_step_run_id", None))
                            if getattr(step, "blocked_by_step_run_id", None)
                            else None
                        ),
                        "started_at": None,
                        "finished_at": None,
                        "duration_seconds": None,
                    }
                )
            return sorted(
                projected,
                key=lambda item: (
                    str(item["asset_display_name"]).casefold(),
                    int(item["pipeline_order"]),
                    str(item["node_key"]),
                ),
            )

    @staticmethod
    def _cursor_page(
        items: list[dict[str, Any]], *, cursor: str | None, limit: int
    ) -> tuple[list[dict[str, Any]], str | None]:
        try:
            offset = int(cursor) if cursor is not None else 0
        except ValueError as error:
            raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422) from error
        if offset < 0:
            raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422)
        page = items[offset : offset + limit]
        next_offset = offset + len(page)
        return page, str(next_offset) if next_offset < len(items) else None

    def step_page(
        self,
        organization_id: str,
        run_id: str,
        *,
        cursor: str | None,
        limit: int,
        module: str | None = None,
        state: str | None = None,
        asset_id: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        items = self.steps(organization_id, run_id, include_outputs=False)
        filtered = [
            item
            for item in items
            if (module is None or item["module_owner"] == module)
            and (state is None or item["state"] == state)
            and (asset_id is None or item["asset_id"] == asset_id)
        ]
        return self._cursor_page(filtered, cursor=cursor, limit=limit)

    def asset_page(
        self,
        organization_id: str,
        run_id: str,
        *,
        cursor: str | None,
        limit: int,
        state: str | None = None,
        module: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        items = self.assets(organization_id, run_id)
        filtered = [
            item
            for item in items
            if (state is None or item["branch_status"] == state)
            and (
                module is None
                or module in item["step_states"]
                or item["current_or_failed_module"] == module
            )
        ]
        return self._cursor_page(filtered, cursor=cursor, limit=limit)

    def output_page(
        self,
        organization_id: str,
        run_id: str,
        *,
        cursor: str | None,
        limit: int,
        module: str | None = None,
        asset_id: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        with self._workflow.uow_factory() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                raise GatewayUnavailable(
                    "MANAGEMENT_DEPENDENCY_FAILED", "workflow snapshot is unavailable", 503
                )
            nodes = {node.node_key: node for node in snapshot.nodes}
            steps = uow.store.list_steps(organization_id, run.run_id)
            step_by_node = {step.node_key: step for step in steps}
            predecessors: dict[str, list[str]] = defaultdict(list)
            for edge in snapshot.edges:
                predecessors[edge.successor].append(edge.predecessor)
            asset_context = self._asset_context(organization_id, snapshot)
            candidates = [
                (step, nodes[step.node_key], artifact)
                for step in steps
                if step.node_key in nodes
                for artifact in step.output_artifacts
                if (module is None or nodes[step.node_key].target_module == module)
                and (asset_id is None or nodes[step.node_key].asset_id == asset_id)
            ]
            candidates.sort(
                key=lambda item: (
                    asset_context[item[1].asset_id]["display_name"].casefold(),
                    self._pipeline_order(item[1].target_module),
                    str(item[2].artifact_id),
                )
            )
            try:
                offset = int(cursor) if cursor is not None else 0
            except ValueError as error:
                raise GatewayUnavailable(
                    "MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422
                ) from error
            if offset < 0:
                raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422)
            selected = candidates[offset : offset + limit]
            lineage = uow.store.list_lineage(organization_id, run.root_run_id)
            is_current = not any(item.replay_of_run_id == run.run_id for item in lineage)
            items = []
            for step, node, artifact in selected:
                upstream = [
                    upstream_artifact
                    for predecessor in predecessors.get(step.node_key, [])
                    for upstream_artifact in step_by_node[predecessor].output_artifacts
                ]
                projected = self._artifact_projection(
                    organization_id,
                    artifact,
                    run_id=str(run.run_id),
                    manifest_id=str(snapshot.read_reference.manifest_id),
                    manifest_version=snapshot.read_reference.manifest_version,
                    asset_id=node.asset_id,
                    asset_display_name=asset_context[node.asset_id]["display_name"],
                    module_owner=node.target_module,
                    step_run_id=str(step.step_run_id),
                    upstream=upstream,
                )
                items.append(
                    {
                        **projected,
                        "is_current_attempt": is_current,
                        "history_status": "CURRENT" if is_current else "HISTORICAL",
                    }
                )
        next_offset = offset + len(selected)
        return items, str(next_offset) if next_offset < len(candidates) else None

    def assets(self, organization_id: str, run_id: str) -> list[dict[str, Any]]:
        with self._workflow.uow_factory() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                return []
            steps = {
                step.node_key: step for step in uow.store.list_steps(organization_id, run.run_id)
            }
            context = self._asset_context(organization_id, snapshot)
            results: list[dict[str, Any]] = []
            for asset in snapshot.assets:
                nodes = [node for node in snapshot.nodes if node.asset_id == asset.asset_id]
                route = next(
                    node.target_module for node in nodes if node.node_key.endswith(":read")
                )
                asset_steps = [steps[node.node_key] for node in nodes]
                states = [step.state for step in asset_steps]
                outputs = [
                    (node.target_module, artifact)
                    for node in nodes
                    for artifact in steps[node.node_key].output_artifacts
                ]
                branch_status = self._branch_status(states)
                results.append(
                    {
                        "asset_id": asset.asset_id,
                        "display_name": context[asset.asset_id]["display_name"],
                        "provider_asset_id": asset.provider_asset_id,
                        "safe_provider_path": context[asset.asset_id]["safe_provider_path"],
                        "source_display_name": context[asset.asset_id]["source_display_name"],
                        "data_kind": asset.data_kind,
                        "mime_type": asset.mime_type,
                        "provider_version": asset.provider_version,
                        "checksum": asset.checksum,
                        "size": asset.size,
                        "route": route,
                        "route_label": "MongoDB → M02" if route == "L2-M02" else "Tài liệu → M03",
                        "branch_status": branch_status,
                        "current_or_failed_module": next(
                            (
                                node.target_module
                                for node in nodes
                                if steps[node.node_key].state
                                in {
                                    "READY",
                                    "DISPATCHED",
                                    "RUNNING",
                                    "RETRY_WAIT",
                                    "FAILED",
                                    "QUARANTINED",
                                }
                            ),
                            None,
                        ),
                        "step_states": {
                            node.target_module: steps[node.node_key].state for node in nodes
                        },
                        "step_summary": [
                            {
                                "step_run_id": str(steps[node.node_key].step_run_id),
                                "module_owner": node.target_module,
                                "operation": node.operation,
                                "state": steps[node.node_key].state,
                                "output_count": len(steps[node.node_key].output_artifacts),
                            }
                            for node in sorted(
                                nodes, key=lambda item: self._pipeline_order(item.target_module)
                            )
                        ],
                        "output_count": len(outputs),
                        "normalized_output_count": sum(module == "L2-M04" for module, _ in outputs),
                        "entity_output_count": sum(module == "L2-M05" for module, _ in outputs),
                    }
                )
            return sorted(results, key=lambda item: str(item["display_name"]).casefold())

    def outputs(self, organization_id: str, run_id: str) -> list[dict[str, Any]]:
        current = self.run(organization_id, run_id)
        return [
            {
                **output,
                "is_current_attempt": bool(current.get("is_latest_attempt")),
                "history_status": ("CURRENT" if current.get("is_latest_attempt") else "HISTORICAL"),
            }
            for step in self.steps(organization_id, run_id)
            for output in step["outputs"]
        ]

    def process_manifest(self, organization_id: str, manifest_id: str) -> dict[str, Any]:
        payload = self._layer1.publication_event(manifest_id, organization_id)
        self._celery.send_task(
            CONSUME_MANIFEST_TASK,
            args=[payload.decode("utf-8")],
            queue=M01_QUEUE,
            ignore_result=True,
        )
        return {
            "manifest_id": manifest_id,
            "state": "QUEUED",
            "message": "\u0110\u00e3 x\u1ebfp h\u00e0ng x\u1eed l\u00fd b\u1eb1ng Layer 2 qua M01.",
        }

    def control(
        self,
        organization_id: str,
        run_id: str,
        action: str,
        actor_id: str,
    ) -> dict[str, Any]:
        with self._workflow.uow_factory() as uow:
            current = uow.store.get_run(organization_id, UUID(run_id))
            lineage = (
                ()
                if current is None
                else uow.store.list_lineage(organization_id, current.root_run_id)
            )
        if current is None:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
        referenced = {
            item.replay_of_run_id for item in lineage if item.replay_of_run_id is not None
        }
        leaves = [item for item in lineage if item.run_id not in referenced]
        if leaves:
            current = max(leaves, key=lambda item: str(item.run_id))
        command = WorkflowControlCommandV1(
            command_id=uuid4(),
            organization_id=organization_id,
            run_id=current.run_id,
            action="REPLAY" if action in {"retry", "restart"} else "CANCEL",
            expected_revision=current.revision,
            actor_id=actor_id,
            reason_code=(
                "L2-M01-OPERATOR-FRESH-RESTART"
                if action == "restart"
                else "L2-M01-OPERATOR-REQUEST"
            ),
            requested_at=datetime.now(UTC),
            correlation=CorrelationV1(correlation_id=uuid4()),
        )
        outcome = self._workflow.control_run(command)
        if action in {"retry", "restart"} and self._dispatch_run is not None:
            self._dispatch_run(organization_id, outcome.outcome_run_id)
        return {
            "run_id": str(outcome.outcome_run_id),
            "state": "QUEUED" if action in {"retry", "restart"} else "CANCELLED",
            "revision": outcome.resulting_revision,
            "restart_mode": (
                "FROM_SCRATCH"
                if action == "restart"
                else "REUSE_COMMITTED" if action == "retry" else None
            ),
        }

    def delete_process(
        self,
        organization_id: str,
        run_id: str,
        actor_id: str,
    ) -> dict[str, Any]:
        try:
            with self._workflow.uow_factory() as uow:
                selected = uow.store.get_run(organization_id, UUID(run_id))
                if selected is None:
                    raise KeyError(run_id)
                lineage_run_ids = tuple(
                    str(item.run_id)
                    for item in uow.store.list_lineage(
                        organization_id, selected.root_run_id
                    )
                )
            root_run_id, deleted_attempts = self._workflow.delete_process(
                organization_id, UUID(run_id)
            )
        except (KeyError, ValueError):
            raise GatewayUnavailable(
                "MANAGEMENT_NOT_FOUND", "Layer 2 process was not found", 404
            ) from None
        deleted_observations = 0
        if self._policy_registry is not None:
            deleted_observations = int(
                self._policy_registry.delete_observations(
                    organization_id, lineage_run_ids
                )
            )
        return {
            "root_run_id": str(root_run_id),
            "deleted_attempts": deleted_attempts,
            "deleted_normalization_observations": deleted_observations,
            "state": "DELETED",
            "deleted_by": actor_id,
        }

    def entities(
        self, organization_id: str, *, limit: int = 100, include_history: bool = False
    ) -> list[dict[str, Any]]:
        runs, _ = self.runs(organization_id, limit=min(limit, 200))
        results: list[dict[str, Any]] = []
        for run in runs:
            if not include_history and (
                not run["is_latest_attempt"] or run["state"] != "SUCCEEDED"
            ):
                continue
            for step in self.steps(organization_id, str(run["run_id"])):
                if step["module_owner"] != "L2-M05":
                    continue
                for output in step["outputs"]:
                    resolution = output.get("resolution")
                    snapshots = (
                        resolution.get("snapshots", []) if isinstance(resolution, dict) else []
                    )
                    if snapshots:
                        for snapshot in snapshots:
                            results.append(
                                {
                                    "projection_kind": "CANONICAL_ENTITY",
                                    "entity_id": snapshot["entity_id"],
                                    "entity_type": snapshot["entity_type"],
                                    "entity_version": snapshot["snapshot_version"],
                                    "snapshot_id": snapshot["snapshot_id"],
                                    "linked_record_count": len(snapshot["member_version_ids"]),
                                    "decision_zone": None,
                                    "run_id": run["run_id"],
                                    "manifest_id": run["manifest_id"],
                                    "manifest_version": run["manifest_version"],
                                    "source_id": run["source_id"],
                                    "source_display_name": run["source_display_name"],
                                    "asset_id": step["asset_id"],
                                    "asset_display_name": step["asset_display_name"],
                                    "batch_artifact_id": output["artifact_id"],
                                    "is_current": bool(run["is_latest_attempt"]),
                                    "history_status": (
                                        "CURRENT" if run["is_latest_attempt"] else "HISTORICAL"
                                    ),
                                    "policy_checksum": snapshot["policy_checksum"],
                                    "snapshot_checksum": snapshot["snapshot_checksum"],
                                }
                            )
                    else:
                        results.append(
                            {
                                "projection_kind": "M05_BATCH",
                                "artifact_id": output["artifact_id"],
                                "artifact_kind": output["artifact_kind"],
                                "artifact_version": output["artifact_version"],
                                "checksum": output["checksum_sha256"],
                                "run_id": run["run_id"],
                                "manifest_id": run["manifest_id"],
                                "manifest_version": run["manifest_version"],
                                "source_id": run["source_id"],
                                "source_display_name": run["source_display_name"],
                                "asset_id": step["asset_id"],
                                "asset_display_name": step["asset_display_name"],
                                "mode": "POLICY_GATED_ENTITY_RESOLUTION",
                                "decision_summary": output.get("decision_summary"),
                                "is_current": bool(run["is_latest_attempt"]),
                                "history_status": (
                                    "CURRENT" if run["is_latest_attempt"] else "HISTORICAL"
                                ),
                            }
                        )
        return results[:limit]

    def entity(self, organization_id: str, entity_id: str) -> dict[str, Any]:
        if self._resolution_runtime is not None:
            with self._resolution_runtime.uow_factory() as uow:
                snapshots = [
                    self._safe_projection(item)
                    for item in uow.store.list_collection("snapshots", organization_id, limit=500)
                    if self._safe_projection(item).get("entity_id") == entity_id
                ]
                memberships = [
                    self._safe_projection(item)
                    for item in uow.store.list_collection("memberships", organization_id, limit=500)
                    if self._safe_projection(item).get("entity_id") == entity_id
                ]
                relations = [
                    self._safe_projection(item)
                    for item in uow.store.list_collection("relations", organization_id, limit=500)
                    if entity_id
                    in {
                        self._safe_projection(item).get("source_ref"),
                        self._safe_projection(item).get("target_ref"),
                    }
                ]
                transitions = [
                    self._safe_projection(item)
                    for item in uow.store.list_collection("transitions", organization_id, limit=500)
                ]
            if snapshots:
                snapshots.sort(key=lambda item: int(item["snapshot_version"]))
                current = snapshots[-1]
                snapshot_ids = {str(item["snapshot_id"]) for item in snapshots}
                relevant_transitions = [
                    item
                    for item in transitions
                    if snapshot_ids.intersection(item.get("source_snapshot_ids", ()))
                    or snapshot_ids.intersection(item.get("successor_snapshot_ids", ()))
                ]
                return {
                    **current,
                    "projection_kind": "CANONICAL_ENTITY",
                    "snapshot_history": snapshots,
                    "memberships": memberships,
                    "relations": relations,
                    "transitions": relevant_transitions,
                }
        for item in self.entities(organization_id, limit=200, include_history=True):
            if item.get("entity_id") == entity_id or item.get("artifact_id") == entity_id:
                return item
        raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "entity result was not found", 404)

    def entity_versions(self, organization_id: str, entity_id: str) -> list[dict[str, Any]]:
        entity = self.entity(organization_id, entity_id)
        history = entity.get("snapshot_history")
        if isinstance(history, list):
            return [cast(dict[str, Any], item) for item in history if isinstance(item, dict)]
        return [entity]

    @staticmethod
    def _pipeline_order(module_owner: str) -> int:
        return {
            "L2-M02": 10,
            "L2-M03": 10,
            "L2-M04": 20,
            "L2-M05": 30,
            "L2-M06": 40,
            "L2-M07": 50,
            "L2-M08": 60,
        }.get(module_owner, 99)

    @staticmethod
    def _branch_status(states: list[str]) -> str:
        for state in ("FAILED", "QUARANTINED", "RUNNING", "DISPATCHED", "RETRY_WAIT", "READY"):
            if state in states:
                return state
        if states and all(state in {"SUCCEEDED", "SKIPPED"} for state in states):
            return "SUCCEEDED"
        if "CANCELLED" in states:
            return "CANCELLED"
        return "PENDING"

    def _source_projection(self, organization_id: str, source_id: str | None) -> dict[str, Any]:
        if not source_id:
            return {}
        with suppress(Exception):
            return self._layer1.source(source_id, organization_id)
        return {}

    def _asset_context(self, organization_id: str, snapshot: Any) -> dict[str, dict[str, str]]:
        source = self._source_projection(organization_id, str(snapshot.read_reference.source_id))
        source_assets = {
            str(item.get("asset_id")): item
            for item in source.get("assets", [])
            if isinstance(item, dict) and item.get("asset_id")
        }
        result: dict[str, dict[str, str]] = {}
        for asset in snapshot.assets:
            published = source_assets.get(asset.asset_id, {})
            metadata = published.get("technical_metadata", {})
            if not isinstance(metadata, dict):
                metadata = {}
            display_name = next(
                (
                    str(value)
                    for value in (
                        published.get("display_name"),
                        published.get("name"),
                        metadata.get("name"),
                        metadata.get("path"),
                        published.get("identity"),
                        asset.provider_asset_id,
                    )
                    if value
                ),
                asset.asset_id,
            )
            result[asset.asset_id] = {
                "display_name": display_name,
                "safe_provider_path": str(metadata.get("path") or asset.provider_asset_id),
                "source_display_name": str(
                    source.get("display_name") or snapshot.read_reference.source_id
                ),
            }
        return result

    def _artifact_projection(
        self,
        organization_id: str,
        artifact: ImmutableArtifactReferenceV1,
        *,
        run_id: str,
        manifest_id: str,
        manifest_version: int,
        asset_id: str,
        asset_display_name: str,
        module_owner: str,
        step_run_id: str,
        upstream: list[ImmutableArtifactReferenceV1],
    ) -> dict[str, Any]:
        projected: dict[str, Any] = {
            **artifact.model_dump(mode="json"),
            "run_id": run_id,
            "manifest_id": manifest_id,
            "manifest_version": manifest_version,
            "asset_id": asset_id,
            "asset_display_name": asset_display_name,
            "step_run_id": step_run_id,
            "module_owner": module_owner,
            "upstream_artifact_ids": [str(item.artifact_id) for item in upstream],
            "item_count": None,
            "created_at": None,
            "resolution": None,
            "decision_summary": None,
        }
        if artifact.artifact_kind == "NORMALIZATION_BATCH" and self._normalization_resolver:
            with suppress(Exception):
                reference = self._normalization_resolver(
                    NormalizationBatchResolveRequestV1(
                        organization_id=organization_id,
                        artifact=artifact,
                    )
                )
                projected["item_count"] = reference.output_count
        if artifact.artifact_kind == "ENTITY_RESOLUTION_BATCH" and self._entity_batch_reader:
            with suppress(Exception):
                cursor: str | None = None
                decisions: list[dict[str, Any]] = []
                snapshots: list[dict[str, Any]] = []
                zones: defaultdict[str, int] = defaultdict(int)
                hard_conflicts = 0
                while True:
                    page = self._entity_batch_reader(
                        EntityResolutionBatchReadRequestV1(
                            organization_id=organization_id,
                            consumer_module="L5-MANAGEMENT",
                            batch_id=artifact.artifact_id,
                            root_checksum=artifact.checksum_sha256,
                            cursor=cursor,
                            page_size=500,
                        )
                    )
                    decisions.extend(item.model_dump(mode="json") for item in page.decisions)
                    snapshots.extend(item.model_dump(mode="json") for item in page.snapshots)
                    for decision in page.decisions:
                        zones[str(decision.decision_zone)] += 1
                        hard_conflicts += sum(
                            str(item.severity) == "FATAL" for item in decision.conflicts
                        )
                    cursor = getattr(page, "next_cursor", None)
                    if cursor is None:
                        break
                projected["item_count"] = len(snapshots)
                projected["decision_summary"] = {
                    "AUTO_LINK": zones["AUTO_LINK"],
                    "NEEDS_REVIEW": zones["NEEDS_REVIEW"],
                    "NO_LINK": zones["NO_LINK"],
                    "hard_conflicts": hard_conflicts,
                    "decision_count": len(decisions),
                }
                projected["resolution"] = {
                    "mode": "CONSERVATIVE_SINGLETON",
                    "auto_link_enabled": False,
                    "snapshots": snapshots,
                    "decisions": decisions,
                }
        return projected

    @staticmethod
    def _annotate_lineages(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for item in items:
            grouped[str(item["root_run_id"])].append(item)
        annotated: list[dict[str, Any]] = []
        for lineage in grouped.values():
            by_parent: dict[str | None, list[dict[str, Any]]] = defaultdict(list)
            for item in lineage:
                by_parent[item.get("replay_of_run_id")].append(item)
            ordered: list[dict[str, Any]] = []
            pending = sorted(by_parent.get(None, []), key=lambda item: str(item["run_id"]))
            while pending:
                current = pending.pop(0)
                if current in ordered:
                    continue
                ordered.append(current)
                pending[0:0] = sorted(
                    by_parent.get(str(current["run_id"]), []),
                    key=lambda item: str(item["run_id"]),
                )
            ordered.extend(item for item in lineage if item not in ordered)
            referenced = {
                str(item["replay_of_run_id"]) for item in lineage if item.get("replay_of_run_id")
            }
            leaves = [item for item in ordered if str(item["run_id"]) not in referenced]
            latest = leaves[-1] if leaves else ordered[-1]
            for index, item in enumerate(ordered, start=1):
                is_latest = item is latest
                annotated.append(
                    {
                        **item,
                        "attempt_number": index,
                        "attempt_count": len(ordered),
                        "is_latest_attempt": is_latest,
                        "is_historical": not is_latest,
                        "latest_run_id": latest["run_id"],
                        "latest_state": latest["state"],
                        "partial_output_count": int(item["normalized_outputs"])
                        + int(item["entity_outputs"]),
                        "cancellation_context": (
                            "REPLAY_SUPERSEDED"
                            if item["state"] == "CANCELLED" and str(item["run_id"]) in referenced
                            else None
                        ),
                    }
                )
        return sorted(
            annotated,
            key=lambda item: (
                str(item.get("source_display_name") or "").casefold(),
                int(item.get("manifest_version") or 0),
                str(item["root_run_id"]),
                int(item["attempt_number"]),
            ),
        )

    def _run_projection(
        self,
        organization_id: str,
        run: Any,
        *,
        uow: Any | None = None,
        snapshots: dict[UUID, Any] | None = None,
        steps_by_run: dict[UUID, tuple[Any, ...]] | None = None,
        source_cache: dict[str, dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        def project(active_uow: Any) -> dict[str, Any]:
            snapshot = (
                snapshots.get(run.snapshot_id)
                if snapshots is not None
                else active_uow.store.get_snapshot(organization_id, run.snapshot_id)
            )
            steps = (
                steps_by_run.get(run.run_id, ())
                if steps_by_run is not None
                else active_uow.store.list_steps(organization_id, run.run_id)
            )
            counts = {
                state: sum(step.state == state for step in steps)
                for state in {
                    "PENDING",
                    "READY",
                    "DISPATCHED",
                    "RUNNING",
                    "RETRY_WAIT",
                    "SUCCEEDED",
                    "FAILED",
                    "SKIPPED",
                    "CANCELLED",
                    "QUARANTINED",
                    "BLOCKED",
                }
            }
            nodes = {} if snapshot is None else {node.node_key: node for node in snapshot.nodes}
            quarantined_asset_count = len(
                {
                    nodes[step.node_key].asset_id
                    for step in steps
                    if step.state == "QUARANTINED" and step.node_key in nodes
                }
            )
            normalized = sum(
                len(step.output_artifacts)
                for step in steps
                if nodes.get(step.node_key) and nodes[step.node_key].target_module == "L2-M04"
            )
            entities = sum(
                len(step.output_artifacts)
                for step in steps
                if nodes.get(step.node_key) and nodes[step.node_key].target_module == "L2-M05"
            )
            step_by_node = {step.node_key: step for step in steps}
            module_progress = {
                module: {
                    "total": sum(node.target_module == module for node in nodes.values()),
                    "succeeded": sum(
                        step.state == "SUCCEEDED"
                        and nodes.get(step.node_key) is not None
                        and nodes[step.node_key].target_module == module
                        for step in steps
                    ),
                }
                for module in ("L2-M02", "L2-M03", "L2-M04", "L2-M05")
            }
            terminal_failure_states = {"FAILED", "QUARANTINED", "BLOCKED", "CANCELLED"}
            final_states: list[str] = []
            if snapshot is not None:
                for asset in snapshot.assets:
                    asset_nodes = sorted(
                        (node for node in snapshot.nodes if node.asset_id == asset.asset_id),
                        key=lambda node: self._pipeline_order(node.target_module),
                    )
                    meaningful = [
                        node
                        for node in asset_nodes
                        if node.target_module in {"L2-M02", "L2-M03", "L2-M04", "L2-M05"}
                        and step_by_node[node.node_key].state != "SKIPPED"
                    ]
                    if meaningful:
                        final_states.append(step_by_node[meaningful[-1].node_key].state)
            completed_assets = sum(state == "SUCCEEDED" for state in final_states)
            failed_assets = sum(state in terminal_failure_states for state in final_states)
            m04_steps = [
                step
                for step in steps
                if step.node_key in nodes and nodes[step.node_key].target_module == "L2-M04"
            ]
            manual_m05_steps = [
                step
                for step in steps
                if step.node_key in nodes
                and nodes[step.node_key].target_module == "L2-M05"
                and nodes[step.node_key].activation_mode == "MANUAL"
            ]
            ready_for_entity_resolution = (
                bool(m04_steps)
                and bool(manual_m05_steps)
                and all(step.state == "SUCCEEDED" for step in m04_steps)
                and all(step.state == "PENDING" for step in manual_m05_steps)
            )
            reference = None if snapshot is None else snapshot.read_reference
            source_id = str(reference.source_id) if reference else None
            if source_id is None:
                source = {}
            elif source_cache is None:
                source = self._source_projection(organization_id, source_id)
            else:
                if source_id not in source_cache:
                    source_cache[source_id] = self._source_projection(
                        organization_id, source_id
                    )
                source = source_cache[source_id]
            return {
                "run_id": str(run.run_id),
                "root_run_id": str(run.root_run_id),
                "replay_of_run_id": str(run.replay_of_run_id) if run.replay_of_run_id else None,
                "organization_id": run.organization_id,
                "correlation_id": str(run.correlation_id),
                "state": run.state,
                "completion_label": (
                    "M04 hoàn tất — sẵn sàng chọn cohort để chạy Entity Resolution"
                    if ready_for_entity_resolution
                    else (
                        f"Ho\u00e0n th\u00e0nh M01\u2013M05 v\u1edbi "
                        f"{quarantined_asset_count} asset \u0111\u01b0\u1ee3c c\u00e1ch ly"
                        if quarantined_asset_count
                        else "Ho\u00e0n th\u00e0nh ph\u1ea1m vi M01\u2013M05"
                    )
                    if run.state == "SUCCEEDED"
                    else None
                ),
                "workflow_phase": (
                    "READY_FOR_ENTITY_RESOLUTION"
                    if ready_for_entity_resolution
                    else "ENTITY_RESOLUTION"
                    if manual_m05_steps
                    and any(step.state != "PENDING" for step in manual_m05_steps)
                    else "SOURCE_PROCESSING"
                ),
                "revision": run.revision,
                "source_id": source_id,
                "source_display_name": source.get("display_name") if source else None,
                "config_version_id": str(reference.config_version_id) if reference else None,
                "manifest_id": str(reference.manifest_id) if reference else None,
                "manifest_version": reference.manifest_version if reference else None,
                "policy_id": snapshot.policy_id if snapshot else None,
                "policy_version": snapshot.policy_version if snapshot else None,
                "snapshot_checksum": run.snapshot_checksum,
                "deadline_at": run.deadline_at.isoformat(),
                "started_at": None,
                "updated_at": None,
                "finished_at": None,
                "duration_seconds": None,
                "step_counts": counts,
                "current_modules": sorted(
                    {
                        nodes[step.node_key].target_module
                        for step in steps
                        if step.state in {"READY", "DISPATCHED", "RUNNING", "RETRY_WAIT"}
                        and step.node_key in nodes
                    }
                ),
                "asset_count": len(snapshot.assets) if snapshot else 0,
                "quarantined_asset_count": quarantined_asset_count,
                "normalized_outputs": normalized,
                "entity_outputs": entities,
                "completed_assets": completed_assets,
                "failed_assets": failed_assets,
                "in_progress_assets": max(
                    0, len(final_states) - completed_assets - failed_assets
                ),
                "module_progress": module_progress,
                "needs_review": 0,
            }

        if uow is not None:
            return project(uow)
        with self._workflow.uow_factory() as active_uow:
            return project(active_uow)


__all__ = [
    "CONSUME_MANIFEST_TASK",
    "M01_QUEUE",
    "Layer2ManagementFacade",
]
