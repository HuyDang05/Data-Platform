from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ResolutionCommand:
    organization_id: str
    command_id: str
    input_artifact_id: str
    input_root: str
    semantic_effect_key: str
    fencing_token: int


@dataclass(frozen=True, slots=True)
class WorkManifest:
    root: str
    member_ids: tuple[str, ...]
    policy_root: str
    review_root: str


@dataclass(frozen=True, slots=True)
class WorkResult:
    state: str
    reference_id: str | None = None
    root: str | None = None
    reason_code: str | None = None
