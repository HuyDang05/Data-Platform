from data_platform.layer2.entity_resolution.domain import Decision, EntitySnapshot, add_member
from data_platform.layer2.entity_resolution.public.v1 import DecisionZone


class ApplyDecision:
    def __call__(
        self, decision: Decision, entity: EntitySnapshot, member_id: str
    ) -> EntitySnapshot:
        return add_member(entity, member_id) if decision.zone == DecisionZone.AUTO_LINK else entity
