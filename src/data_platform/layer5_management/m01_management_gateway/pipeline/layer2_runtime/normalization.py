"""L2-M04 policies and normalized output previews."""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import suppress
from typing import Any, cast
from uuid import UUID

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m04_cleaning_normalization.domain.errors import (
    NormalizationError,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    MappingPolicyV1,
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceV1,
    NormalizationBatchResolveRequestV1,
    NormalizationPolicyV1,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.normalized_output_preview import (
    BatchSummary,
    decode_preview_cursor,
    encode_preview_cursor,
    project_output,
)

from .base import Layer2FacadeBase
from .common import NORMALIZED_SUMMARY_CACHE_SIZE


class NormalizationViews(Layer2FacadeBase):
    """L2-M04 policies and normalized output previews."""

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
        with self._read_uow() as uow:
            run = uow.store.get_run(organization_id, run_uuid)
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                raise GatewayUnavailable(
                    "MANAGEMENT_DEPENDENCY_FAILED", "workflow snapshot is unavailable", 503
                )
            run_steps = uow.store.list_steps(organization_id, run.run_id)
        nodes = {node.node_key: node for node in snapshot.nodes}
        assets = {asset.asset_id: asset for asset in snapshot.assets}
        for step in run_steps:
            node = nodes.get(step.node_key)
            if node is None or node.target_module != "L2-M04":
                continue
            for artifact in step.output_artifacts:
                if artifact.artifact_id != artifact_uuid:
                    continue
                context = self._asset_context(organization_id, snapshot).get(node.asset_id, {})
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
            return self._resolve_reference(organization_id, artifact)
        except (NormalizationError, ValueError) as error:
            raise GatewayUnavailable(
                "L2_M04_OUTPUT_NOT_FOUND", "M04 normalized batch is not sealed", 404
            ) from error

    def _resolve_reference(
        self, organization_id: str, artifact: ImmutableArtifactReferenceV1
    ) -> NormalizationBatchReferenceV1:
        """Cached lookup of a sealed (immutable) M04 batch reference."""
        key = (organization_id, artifact.artifact_id, artifact.checksum_sha256)
        cached = self._normalization_references.get(key)
        if cached is None:
            if self._normalization_resolver is None:
                raise GatewayUnavailable(
                    "L2_M04_OUTPUT_READER_UNAVAILABLE", "M04 output reader unavailable", 503
                )
            cached = self._normalization_resolver(
                NormalizationBatchResolveRequestV1(
                    organization_id=organization_id, artifact=artifact
                )
            )
            self._normalization_references.put(key, cached)
        return cast(NormalizationBatchReferenceV1, cached)

    def _prime_normalization_references(
        self, organization_id: str, artifacts: Sequence[ImmutableArtifactReferenceV1]
    ) -> None:
        """Resolve every uncached M04 batch of a view in one round trip instead of one each."""
        resolve_many = getattr(self._normalization_resolver, "resolve_many", None)
        if not callable(resolve_many):
            return
        missing = [
            artifact
            for artifact in artifacts
            if artifact.artifact_kind == "NORMALIZATION_BATCH"
            and self._normalization_references.get(
                (organization_id, artifact.artifact_id, artifact.checksum_sha256)
            )
            is None
        ]
        if not missing:
            return
        # Best effort: anything left unresolved falls back to the single lookup and its errors.
        with suppress(NormalizationError, ValueError):
            for artifact_id, reference in resolve_many(organization_id, missing).items():
                self._normalization_references.put(
                    (organization_id, artifact_id, reference.root_checksum), reference
                )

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
        include_source: bool = False,
    ) -> dict[str, Any]:
        """Return a window of verbatim M04 outputs from one sealed batch.

        With ``include_source`` every field/element also carries its pre-M04
        value read from the upstream M02/M03 artifact.
        """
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
        items = [project_output(item, position + index) for index, item in enumerate(selected)]
        source_error: str | None = None
        if include_source:
            if self._upstream_source is None:
                source_error = "UPSTREAM_READER_UNAVAILABLE"
            else:
                try:
                    self._upstream_source.enrich(organization_id, selected, items, position)
                except Exception as error:  # upstream view must not hide M04 output
                    source_error = type(error).__name__
        return {
            **context,
            **self._batch_header(reference),
            "position_start": position,
            "items": items,
            "next_cursor": next_cursor,
            "source_included": include_source and source_error is None,
            "source_error": source_error,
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
