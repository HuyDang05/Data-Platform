from collections.abc import Callable

from .tasks import STAGES, ResolutionTasks


def register_entity_resolution_tasks(
    register: Callable[[str, Callable[..., object]], None], tasks: ResolutionTasks
) -> tuple[str, ...]:
    names = tuple(f"layer2.m05.{stage}" for stage in STAGES)
    for stage, name in zip(STAGES, names, strict=True):
        register(name, lambda *args, _stage=stage, **kwargs: tasks.run(_stage, *args, **kwargs))
    return names
