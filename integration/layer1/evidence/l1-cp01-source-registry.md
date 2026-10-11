# L1-CP01 — Source Registry lifecycle evidence

Date: 2026-10-11  
Result: **PASS for module-local business logic**

Scenario: `tests/layer1/e2e/checkpoints/test_cp01_m01_lifecycle.py`

The deterministic public-port flow executed:

1. Register PostgreSQL source and immutable DRAFT config v1.
2. Replay identical registration with the original result and no duplicate effects.
3. Publish v1 using same-version validation/discovery facts and an enabled adapter descriptor.
4. Create DRAFT v2 while v1 remains PUBLISHED.
5. Disable and persist a correlated `REFERENCE_REVOKE_REQUESTED` intent as PENDING.
6. Consume a fake M03 `REVOKED` outcome without M03 database access or lifecycle ownership.
7. Issue a one-time archive confirmation and transition DISABLED to terminal ARCHIVED.
8. Retain config history, five committed audit facts and five transactional outbox facts.

Module-local HTTP tests also exercised registration/replay, detail/list, metadata update, config
history/detail, publish, disable, archive confirmation, archive, audit history, strict extra-field
rejection and safe stale-ETag Problem Details.

No provider call, credential resolution, M02/M03 internal import or global bootstrap mount occurred.
