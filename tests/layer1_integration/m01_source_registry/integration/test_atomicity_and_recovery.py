"""Unit-of-work rollback and replay recovery integration tests."""

from unittest.mock import MagicMock

import pytest

from data_platform.layer1_integration.m01_source_registry.infrastructure.db.unit_of_work import (
    SqlUnitOfWork,
)

pytestmark = pytest.mark.integration


def test_uncommitted_unit_of_work_rolls_back_and_closes() -> None:
    session = MagicMock()
    factory = MagicMock(return_value=session)

    with SqlUnitOfWork(factory):
        pass

    session.rollback.assert_called_once_with()
    session.close.assert_called_once_with()


def test_exception_rolls_back_even_after_partial_repository_work() -> None:
    session = MagicMock()
    factory = MagicMock(return_value=session)

    with pytest.raises(RuntimeError, match="fault"), SqlUnitOfWork(factory):
        session.add(object())
        raise RuntimeError("fault")

    session.commit.assert_not_called()
    session.rollback.assert_called_once_with()
