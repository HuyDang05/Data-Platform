import pytest
from pydantic import ValidationError

from data_platform.layer3_storage.m03_knowledge_graph.public.v1.write import GraphWritePageV1


@pytest.mark.contract
def test_graph_write_requires_complete_typed_endpoints(graph_page: GraphWritePageV1) -> None:
    assert graph_page.relations[0].relation_version == graph_page.manifest_version
    payload = graph_page.model_dump(mode="json")
    payload["entities"] = payload["entities"][:1]
    with pytest.raises(ValidationError, match="endpoint"):
        GraphWritePageV1.model_validate(payload)


@pytest.mark.contract
def test_graph_write_page_is_bounded(graph_page: GraphWritePageV1) -> None:
    payload = graph_page.model_dump(mode="json")
    payload["entities"] = []
    payload["relations"] = []
    with pytest.raises(ValidationError, match="1-500"):
        GraphWritePageV1.model_validate(payload)
