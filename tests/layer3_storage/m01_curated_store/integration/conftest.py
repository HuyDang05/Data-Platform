import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m01_curated_store.infrastructure.db.models import Base
from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedWriteRequestV1


@pytest.fixture
def sqlite_session() -> Session:
    engine = create_engine("sqlite://")
    connection = engine.connect().execution_options(schema_translate_map={"layer3_curated": None})
    Base.metadata.create_all(connection)
    session = Session(bind=connection, expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        connection.close()
        engine.dispose()


@pytest.fixture
def write_request() -> CuratedWriteRequestV1:
    path = Path("specs/l3-m01-curated-store/contracts/examples/curated-write-v1.json")
    return CuratedWriteRequestV1.model_validate(json.loads(path.read_text())["valid"])
