from celery import Celery

from ..composition import MetadataLineageComposition
from .tasks import register_metadata_lineage_tasks


def register(
    celery: Celery,
    composition: MetadataLineageComposition,
    *,
    organization_ids: tuple[str, ...] = (),
) -> None:
    register_metadata_lineage_tasks(celery, composition, organization_ids=organization_ids)


__all__ = ["register"]
