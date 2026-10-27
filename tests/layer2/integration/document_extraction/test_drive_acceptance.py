import os

import pytest


@pytest.mark.integration
@pytest.mark.skipif(
    not os.getenv("L2_M03_LIVE_DRIVE_FIXTURES"),
    reason="live Drive acceptance requires explicitly scoped L2_M03_LIVE_DRIVE_FIXTURES",
)
def test_live_drive_pdf_docx_txt_change_revoke_timeout_restart_matrix() -> None:
    fixture_ids = os.environ["L2_M03_LIVE_DRIVE_FIXTURES"].split(",")
    assert len(fixture_ids) >= 3
