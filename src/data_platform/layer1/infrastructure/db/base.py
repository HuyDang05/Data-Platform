"""Declarative metadata owned by the Layer 1 catalog migration namespace."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

LAYER1_SCHEMA = "layer1_catalog"


class Base(DeclarativeBase):
    metadata = MetaData(schema=LAYER1_SCHEMA)
