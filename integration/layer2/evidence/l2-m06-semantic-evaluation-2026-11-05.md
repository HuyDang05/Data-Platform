# L2-M06 frozen three-mode evaluation

Execution date: 2026-11-06 (Asia/Saigon)

The same deterministic one-case frozen evaluator fixture was executed for `RULE_ONLY`,
`SINGLE_AGENT` and `MULTI_AGENT` plumbing. It produced precision/recall/F1/grounding `1.0`, mean
synthetic cost `10` microunits and Wilson lower bound approximately `0.2065`. The small fixture is a
plumbing check only; its Wilson bound is insufficient for quality promotion.

Real provider modes remain `BLOCKED_CONFIGURATION` because the required endpoint/secret/model/
tokenizer/prompt/calibration pins are absent. Therefore no production precision, calibration,
grounding or cost claim is made, and provider-quality acceptance remains open.
