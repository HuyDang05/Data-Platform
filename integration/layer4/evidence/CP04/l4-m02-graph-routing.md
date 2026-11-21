# L4-M02 CP04 graph routing

Local typed Customer-to-Order/Ticket DAG and selector gating passed. CURRENT GRAPH remains disabled
by default; it can be composed only with an explicit compatible M04-to-M03 token mapping. PINNED
selectors remain exact.

Status on 2026-11-21: **BLOCKED**. No accepted real L3-M03 path target or token mapping was supplied.
`DocumentMention -> Order` remains intentionally unsupported and returns
`L4-M02-UNSUPPORTED-RELATION-PATH`; no missing relation was synthesized.
