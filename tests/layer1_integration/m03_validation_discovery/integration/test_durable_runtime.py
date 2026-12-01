from pathlib import Path
from unittest.mock import MagicMock

from celery import Celery

from data_platform.layer1_integration.wiring.composition import build_layer1_composition


def test_main_composition_registers_real_durable_run_tasks_without_demo(tmp_path: Path) -> None:
    database = MagicMock()
    celery = Celery("layer1-composition-test", broker="memory://")

    composition = build_layer1_composition(
        database=database, celery=celery, credential_store_root=tmp_path / "credentials"
    )

    assert composition.ready
    assert composition.provider_execution_ready
    assert "layer1.m03.execute_validation" in celery.tasks
    assert "layer1.m03.execute_discovery" in celery.tasks
    assert len(composition.management_gateway.connectors()) == 15
