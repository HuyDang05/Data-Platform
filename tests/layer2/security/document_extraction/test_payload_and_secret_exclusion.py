import json

import pytest

from data_platform.layer2.document_extraction.infrastructure.db.models import Base
from data_platform.layer2.document_extraction.infrastructure.messaging.serialization import (
    deserialize_command,
)


@pytest.mark.security
def test_sql_and_messages_exclude_body_secret_and_path_canaries() -> None:
    prohibited = {"body", "text", "credential", "token", "secret", "raw_path"}
    for table in Base.metadata.sorted_tables:
        assert not prohibited.intersection(column.name for column in table.columns)
    payload = {
        "schema_version": "1.0",
        "document_body": "CANARY-BODY",
        "token": "CANARY-TOKEN",
    }
    with pytest.raises(ValueError, match="prohibited"):
        deserialize_command(json.dumps(payload).encode())
