# L2-M06 Semantic Enrichment & Relation Extraction

M06 turns the exact, clean facts of a unit — its M04 outputs (normalized records or document
elements) and the M05 graph (canonical entities, typed relations) — into business-level results.
Every result carries exact evidence (M04 record / element, M05 entity / relation), a SEMCONF-1
confidence and a disposition (ACCEPTED, REVIEW_REQUIRED, REJECTED). The rules come from the
checksum-pinned M06 policy in the persistent registry; M06 never invents field semantics.

Status (verified against code and data, 2026-11-19): implemented and running in the development
runtime; one step per asset (`ExecuteSemanticStep`, driven by `SemanticEnrichmentStepExecutor`),
opened by an explicit operator action (`m06_activation = MANUAL`).

## Which runs reach M06

Both source kinds do. M07 is documents-only; M06 is not.

| Source | Chain | Typical results |
|---|---|---|
| MongoDB records | M02 → M04 → M05 → **M06** | `relation.placed / raised_by / concerns_order` (projections of M05 relations), `customer.order_count / ticket_count / document_mention_count` (relation counts), `ticket.first_response_minutes` and `ticket.first_response_sla` (derived value and assessment) |
| Files (PDF/DOCX/TXT) | M03 → M04 → M05 → **M06** → M07 | `document.type`, `document.topic.*`, `document.claim.*`, `document.policy_reference.*`, `document.mention.*`, `relation.mentions`, `document.summary` |

## Two classes of rules

* **Deterministic** — exact projections of M05 facts, relation counts and arithmetic derivations under
  a pinned policy (e.g. minutes between two record fields, SLA thresholds by priority). Score 10000,
  machine-accepted. Every record-run result is of this class.
* **Heuristic** — keyword rules over untrusted document text (type, topics, claims). Their score is
  capped below machine acceptance, so they need review unless corroborated.

## Optional model assist (Gemini)

When `m06_model_status()` is `CONFIGURED` the runtime runs in `SINGLE_AGENT` mode: a free-tier model
(`ModelAssist`, `GeminiDocumentReader`) reads only the documents the rules cannot settle
(`call_when`, default `UNCLASSIFIED`), with caching, per-step/per-day budgets and a circuit breaker
(rules continue alone). Every topic / claim / type the model returns must quote text that is really on
the cited line, otherwise it is discarded. Adjudication per result:

| Tier | Meaning | Disposition |
|---|---|---|
| `CORROBORATED` | rule and model agree on verified evidence | ACCEPTED when calibrated |
| `MODEL_ONLY` | only the model found it | REVIEW_REQUIRED (`MODEL_ONLY_REQUIRES_REVIEW`) |
| `CONFLICT` | the rule fired, the model did not confirm | REVIEW_REQUIRED |

`document.summary` is produced by the model only and always goes to review. The provenance of each
result is recorded in its payload (`processors`: RULE / MODEL); M08 reports it per unit and per review
item.

## Review

Human decisions are taken in M08 (APPROVE / REJECT). M08 applies them through
`ApplySemanticReviewOutcome`, which creates the immutable successor version n+1 (ACCEPTED with
`HUMAN_REVIEWED` basis, or REJECTED), moves the logical head (keeping the reviewed content, so a re-run
of M06 over unchanged inputs keeps the decision) and records an idempotent receipt per outcome.

## Boundaries

M06 reads M04 and M05 only through their public readers and publishes its batches through
`public/v1` (`SemanticBatchReader`: batches, pages by view, artifact bodies and payloads in bulk).
It does not chunk, embed, publish manifests or write Layer 3.
