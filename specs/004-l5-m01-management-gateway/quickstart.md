# Quickstart: L5-M01 and Operational Layer 1

1. Configure the existing file-backed database/dev-token/broker secrets.
2. Run `uv run python -m data_platform.bootstrap migrate`; expect ordered Foundation and Layer 1
   outcomes.
3. Run `uv run python -m data_platform.bootstrap migration-status`; both namespaces must be
   compatible.
4. Start API and worker using the existing bootstrap roles.
5. Fetch `/api/management/v1/connectors`; expect exactly 15 sanitized definitions and no AVAILABLE
   connector until conformance exists.
6. A catalog-only mutation must fail without provider invocation.
7. In integration tests, bind the deterministic adapter, request a run, process it through the
   registered worker task, rebuild composition and verify the same durable terminal state.
8. Run contract, architecture, unit, integration, migration, worker/recovery and redaction gates.

This guide does not claim CP03-v2 PASS or require a React frontend/real provider.
