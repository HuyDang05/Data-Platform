import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer3_storage.m03_knowledge_graph.public.v1.write import GraphWritePageV1


@pytest.mark.contract
def test_draft_schemas_parse_and_contract_rejects_unknown_fields(
    graph_page: GraphWritePageV1,
) -> None:
    schema_dir = Path("specs/l3-m03-knowledge-graph/contracts")
    assert (
        len(
            [
                json.loads(path.read_text(encoding="utf-8"))
                for path in schema_dir.glob("*.schema.json")
            ]
        )
        == 5
    )
    payload = graph_page.model_dump(mode="json")
    payload["unknown"] = True
    with pytest.raises(ValidationError):
        GraphWritePageV1.model_validate(payload)
