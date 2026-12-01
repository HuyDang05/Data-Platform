from typing import Literal

from ...domain.jobs import Job, deterministic_job_key
from ...domain.manifests import RegistrationDecision, compare_registration
from ...ports.manifest_reader import ManifestReader
from ...ports.persistence import CatalogRepository
from ...public.v1.intake import ManifestIntakeRequestV1, ManifestIntakeResultV1


class RegisterManifest:
    def __init__(self, reader: ManifestReader, repository: CatalogRepository) -> None:
        self._reader = reader
        self._repository = repository

    def execute(self, request: ManifestIntakeRequestV1) -> ManifestIntakeResultV1:
        manifest = self._reader.read_exact(
            request.organization_id,
            request.manifest_id,
            request.manifest_version,
            request.manifest_checksum,
        )
        current = self._repository.get_manifest_slot(
            request.organization_id, manifest.identity.scope_key, request.manifest_version
        )
        decision = compare_registration(current, manifest)
        job_id = deterministic_job_key(
            request.organization_id,
            request.manifest_id,
            request.manifest_version,
            request.manifest_checksum,
        )
        if decision == RegistrationDecision.CONFLICT:
            return self._result(request, job_id, "CONFLICT", "L3-M04-CHECKSUM-CONFLICT")
        existing = self._repository.get_job_for_manifest(
            request.organization_id,
            request.manifest_id,
            request.manifest_version,
            request.manifest_checksum,
        )
        if existing is not None:
            return self._result(request, existing.job_id, "UNCHANGED")
        job = Job.new(
            job_id,
            request.organization_id,
            request.manifest_id,
            request.manifest_version,
            request.manifest_checksum,
        )
        saved = self._repository.save_manifest_and_job(manifest, job)
        return self._result(request, saved.job_id, "REGISTERED")

    @staticmethod
    def _result(
        request: ManifestIntakeRequestV1,
        job_id: str,
        status: Literal["REGISTERED", "UNCHANGED", "CONFLICT", "REJECTED"],
        error_code: str | None = None,
    ) -> ManifestIntakeResultV1:
        return ManifestIntakeResultV1(
            organization_id=request.organization_id,
            correlation_id=request.correlation_id,
            manifest_id=request.manifest_id,
            manifest_version=request.manifest_version,
            manifest_checksum=request.manifest_checksum,
            job_id=job_id,
            status=status,
            error_code=error_code,
        )


__all__ = ["RegisterManifest"]
