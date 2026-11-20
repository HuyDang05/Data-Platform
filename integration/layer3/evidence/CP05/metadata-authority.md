# CP02 / M04 authority status

Status: **BLOCKED**. L3-M04 is not implemented in this workspace, so no real route, reference
receipt, durable checkpoint, completed receipt, head token or visibility command can be captured.

M03 exposes a fail-closed authority port and reports `WAITING_FOR_L3_M04`. The worker validates
the exact task before reading pages and acknowledges only after the graph page receipt/root is
committed. A local failure test proves crash-after-commit/before-ack replays as unchanged, but
that test is not evidence of a real M04 checkpoint.
