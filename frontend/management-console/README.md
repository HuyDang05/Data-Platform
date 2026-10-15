# Legacy management console — DEPRECATED

Status: `LEGACY / DEPRECATED / ROLLBACK ONLY`.

This static HTML/CSS/JavaScript console is preserved until L5-M02 reaches a later full-parity
checkpoint. Do not extend it and do not mount it alongside the new application at the same
production root. Its historical automatic workflow behavior is not valid for current scope.

Rollback is selection-only: stop serving `frontend/management-web-app/dist`, then restore this
directory as the single static root. No Layer 1 data or migrations are changed.
