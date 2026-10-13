"""Infrastructure probe tests that preserve secret boundaries."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from pydantic import SecretStr

from data_platform.foundation.infrastructure.health.probes import RedisPingProbe


@pytest.mark.unit
def test_redis_probe_resolves_secret_only_at_client_boundary() -> None:
    client = MagicMock()
    client.ping.return_value = True
    broker = SecretStr("rediss://default:synthetic-value@redis.example.com:16379/0")

    with patch(
        "data_platform.foundation.infrastructure.health.probes.Redis.from_url",
        return_value=client,
    ) as from_url:
        result = RedisPingProbe(broker, timeout_seconds=1).check()

    assert result.status == "up"
    from_url.assert_called_once_with(
        broker.get_secret_value(),
        socket_connect_timeout=1,
        socket_timeout=1,
    )
    client.close.assert_called_once_with()
    assert "synthetic-value" not in repr(RedisPingProbe(broker, timeout_seconds=1))
