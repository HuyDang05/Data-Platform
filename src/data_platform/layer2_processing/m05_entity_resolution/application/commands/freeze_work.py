from data_platform.layer2_processing.m05_entity_resolution.domain import ResolutionSession, freeze


class FreezeWork:
    def __call__(
        self, session: ResolutionSession, member_ids: tuple[str, ...], impact_edges: tuple[str, ...]
    ) -> ResolutionSession:
        return freeze(session, member_ids, impact_edges)
