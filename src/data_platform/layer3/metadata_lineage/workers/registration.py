from celery import Celery

from ..composition import MetadataLineageComposition
from .tasks import register_metadata_lineage_tasks


def register(celery: Celery, composition: MetadataLineageComposition) -> None:
    register_metadata_lineage_tasks(celery, composition)


__all__ = ["register"]
