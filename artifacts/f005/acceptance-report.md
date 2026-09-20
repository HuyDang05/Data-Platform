# F005 acceptance report

Proposal-only classification. F005 does not approve, verify, or publish.

## Four modes on Fixture A (`ERP_DB.public.tbl_24`)

| Run | Effective mode | Methods | Degraded | Route | VERIFIED |
| --- | --- | --- | --- | --- | --- |
| A-RULE_ONLY | RULE_ONLY | RULE | False | NEEDS_MORE_CONTEXT | False |
| A-RULE_GLOSSARY | RULE_GLOSSARY | GLOSSARY, RULE | False | NEEDS_MORE_CONTEXT | False |
| A-RULE_GLOSSARY_CONTEXT | RULE_GLOSSARY_CONTEXT | GLOSSARY, RULE | False | NEEDS_MORE_CONTEXT | False |
| A-FULL-fake | FULL | LLM, RULE | False | NEEDS_MORE_CONTEXT | False |
| A-FULL-disabled | RULE_GLOSSARY_CONTEXT | GLOSSARY, RULE | True | NEEDS_MORE_CONTEXT | False |

## Gold safety / conflict

- F (verified Finance vs HR): route `PENDING_REVIEW`, HIGH conflict kept separate.
- G (no evidence): route `NEEDS_MORE_CONTEXT`.
- H (credential-like): state `BLOCKED`, route `BLOCKED`.

## Trace

JSON dump: `artifacts/f005/eval-p1.json`

0 claims used `verification_status=VERIFIED`.
