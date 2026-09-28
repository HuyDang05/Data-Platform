"""Declarative metadata owned by the Layer 2 processing migration namespace."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

LAYER2_SCHEMA = "layer2_processing"


class Base(DeclarativeBase):
    metadata = MetaData(schema=LAYER2_SCHEMA)
