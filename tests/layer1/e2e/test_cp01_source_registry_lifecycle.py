"""Compatibility entrypoint for the task-specified CP01 test path."""

from tests.layer1.e2e.checkpoints.test_cp01_m01_lifecycle import (
    test_cp01_create_publish_version_disable_revoke_and_archive,
)

__all__ = ["test_cp01_create_publish_version_disable_revoke_and_archive"]
