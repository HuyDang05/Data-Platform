from collections.abc import Callable


class ResolutionTasks:
    def __init__(self, handlers: dict[str, Callable[..., object]]) -> None:
        self.handlers = handlers

    def run(self, stage: str, *args: object, **kwargs: object) -> object:
        if stage not in self.handlers:
            raise ValueError("unknown M05 worker stage")
        return self.handlers[stage](*args, **kwargs)


STAGES = (
    "claim",
    "resolve",
    "freeze",
    "candidate",
    "score",
    "apply",
    "seal",
    "recover",
    "evaluate",
)
