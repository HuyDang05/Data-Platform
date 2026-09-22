"""Load a stored decision package. Reuses F004 ACL; does not retrieve."""

from __future__ import annotations

from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.reviewer_directory import ReviewerDirectory
from data_platform.layer1.application.use_cases.inspect_review_freshness import (
    inspect_task_freshness,
    persist_stale_if_needed,
)
from data_platform.layer1.application.use_cases.list_review_queue import reviewer_profile
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.domain.decision_package import (
    DecisionPackage,
    PackageAsset,
    assemble_decision_package,
)
from data_platform.layer1.domain.eligibility import can_see_task
from data_platform.layer1.domain.metadata import DataAsset
from data_platform.layer1.domain.review_states import is_terminal
from data_platform.shared.contracts.access import AccessContext


def _native_name(asset: DataAsset) -> str:
    identity = asset.external_identity
    object_name = getattr(identity, "object_name", None)
    if object_name:
        return str(object_name)
    relative = getattr(identity, "relative_path", None)
    if relative:
        return str(relative)
    return asset.display_name


def _fqn(asset: DataAsset) -> str | None:
    identity = asset.external_identity
    database = getattr(identity, "database_name", None)
    schema = getattr(identity, "schema_name", None)
    object_name = getattr(identity, "object_name", None)
    if database and schema and object_name:
        return f"{database}.{schema}.{object_name}"
    return None


class GetDecisionPackage:
    def __init__(
        self, repository: CatalogRepository, directory: ReviewerDirectory
    ) -> None:
        self._repository = repository
        self._directory = directory

    def execute(self, task_id: UUID, *, context: AccessContext) -> DecisionPackage:
        reviewer = reviewer_profile(self._directory, context.actor_id)
        with self._repository.transaction() as unit:
            task = unit.load_review_task(context.tenant_id, task_id)
            if task is None or not can_see_task(task, reviewer, context.tenant_id):
                raise ResourceNotFoundError("Review task was not found")
            asset = unit.get_asset(task.tenant_id, task.asset_id)
            if asset is None:
                raise ResourceNotFoundError("Review task was not found")
            version = unit.load_asset_version_number(
                task.tenant_id, task.asset_id, task.asset_version
            )
            fingerprint = (
                version.fingerprint if version is not None else asset.current_fingerprint
            )
            claims = tuple(unit.list_semantic_claims(task.tenant_id, task.classification_run_id))
            links = tuple(unit.list_evidence_links(task.tenant_id, task.classification_run_id))
            conflicts = tuple(
                unit.list_conflict_reports(task.tenant_id, task.classification_run_id)
            )
            safety = unit.load_safety_decision(task.tenant_id, task.classification_run_id)
            verified = tuple(
                unit.list_verified_annotations(
                    task.tenant_id, task.asset_id, task.asset_version
                )
            )
            context_payload = None
            run = unit.load_classification_run(task.tenant_id, task.classification_run_id)
            package_id = None if run is None else run.versions.context_package_id
            if package_id is not None:
                context_payload = unit.get_context_package_payload(task.tenant_id, package_id)
            freshness = inspect_task_freshness(unit, task)
            if freshness.stale and not is_terminal(task.status):
                task = persist_stale_if_needed(unit, task)
        return assemble_decision_package(
            task,
            asset=PackageAsset(
                asset_id=asset.id,
                asset_version=task.asset_version,
                display_name=asset.display_name,
                native_name=_native_name(asset),
                asset_type=asset.asset_type.value,
                schema_fingerprint=fingerprint,
                fqn=_fqn(asset),
            ),
            claims=claims,
            evidence_links=links,
            context_payload=context_payload,
            conflicts=conflicts,
            safety=safety,
            existing_verified=verified,
            principal_id=context.actor_id,
        )
