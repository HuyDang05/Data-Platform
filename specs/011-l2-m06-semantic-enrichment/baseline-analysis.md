# Baseline analysis — L2-M06 Semantic Enrichment & Relation Extraction

## Baseline identity

- Repository: `HuyDang05/Data-Platform`
- Commit: `2fd0fd202f44946cb2a4cd0dc6867306e5b13108`
- Subject: `feat(layer2): implement wave 4 durable publication`
- D2 declares the same commit as code baseline.
- Pre-existing user changes: `src/data_platform/layer1/management_runtime.py` and
  `frontend/management-web-app/tsconfig.app.tsbuildinfo`; untouched by this workflow.

`IMPLEMENTED` means executable logic exists, not acceptance. `SKELETON` is package/name/placeholder;
`MISSING` is absent. Verification is separately `VERIFIED_WITH_EVIDENCE`, `UNVERIFIED` or `BLOCKED`.

## Inventory with evidence

| Area | Implementation | Verification | Path/symbol | Consequence |
| --- | --- | --- | --- | --- |
| M06 package | SKELETON | UNVERIFIED | `src/data_platform/layer2/semantic_enrichment/README.md`; empty subpackages | No business behavior exists |
| M06 operation | SKELETON | UNVERIFIED | `processing_workflow/public/v1/steps.py::EXTRACT_SEMANTICS` | Route name is not implementation |
| M01–M05 runtime | IMPLEMENTED | LOCAL EVIDENCE | workflow/runtime executors and Wave 4 evidence | Preserve compatibility |
| Current DAG | IMPLEMENTED/INSUFFICIENT | UNVERIFIED for M06 | `domain/snapshots.py`: M05/M06/M07 all after M04; M08 per asset | Needs profile-aware/aggregate V2 |
| Command/status V1 | IMPLEMENTED | LOCAL CONTRACT | `public/v1/steps.py`: ≤64 inputs, no generation/wait states | Add V2, do not mutate V1 |
| Input selection | IMPLEMENTED/INSUFFICIENT | UNVERIFIED | `runtime_executors.py` uses `input_artifacts[0]` | Must use role-based bundle |
| M04 outputs | IMPLEMENTED | LOCAL DETERMINISTIC | `cleaning_normalization/public/v1/outputs.py`, `values.py` | Preserve typed states/values |
| M04 resolver V1 | IMPLEMENTED/NARROW | LOCAL M05 | `public/v1/reader.py` resolver consumer fixed to M05 | V2 resolver/evidence needed |
| Durable evidence mapping | MISSING/PARTIAL | BLOCKED | no public durable V2 resolver; D2 records process-local gap | Semantic publish blocked |
| M05 outputs | IMPLEMENTED | LOCAL SYNTHETIC | `entity_resolution/public/v1/*` | Consume public exact view only |
| M05 page V1 | IMPLEMENTED/INCOMPLETE | UNVERIFIED for M06 | `public/v1/reader.py` omits members/review requirements | V2 page required |
| Canonical attribute value | INSUFFICIENT | UNVERIFIED | `entities.py::CanonicalAttributeV1` has evidence refs, not value | Never infer value from snapshot |
| M05 review apply | SKELETON/ORACLE | BLOCKED | `ports/review.py`, `application/commands/apply_review.py` | Published apply/receipt needed |
| Publication V2 | IMPLEMENTED | LOCAL WAVE4 | `contracts/v2/artifacts.py`, `publication/application/service.py` | Intermediate only |
| Publication gate | IMPLEMENTED/INSUFFICIENT | BLOCKED final | `publication_gate(completed_modules)` | Capability boolean is not run evidence |
| L5 M06 | SKELETON/status | UNVERIFIED | management runtime says `NOT_IMPLEMENTED` | UI/review remains L5/M08 |
| M06 migration/tests | MISSING | BLOCKED | no M06 migration/runtime tests | PLAN/IMPLEMENT work later |

## Documentation drift

1. `docs/architecture/boundaries.md` still describes Layer 2 as foundation-only, while source has
   M01–M05 and Wave 4. Current source/evidence is factual baseline.
2. D1 section 18/process appendix describe pre-package history. D2 (2026-11-05) targets current
   commit and supersedes implementation facts while retaining MVP/BR/AC intent.
3. Older process uses development `Layer3ArtifactPortV1`; current V2 is intermediate durability.
   D2 requires additive final V3 owned by M08, not reinterpretation of acknowledgement V2.
4. High-level dependency graph remains valid but D2 refines M06 dependency by profile and makes
   M08 one aggregate final node per run.

## Dependency / delta register

| Delta | Owner → consumer | Current | Required change | Compatibility | Gate |
| --- | --- | --- | --- | --- | --- |
| D-01 | M04→M06 | V1 reader/resolver | V2 exact resolver/page/evidence/durable locator | Additive, V1 unchanged | Evidence-bound M06 blocked |
| D-02 | M05→M06 | V1 page lacks members/requirements | V2 collection pages/counts/roots | Additive | Identity profiles blocked |
| D-03 | M05→M06/M08 | No exact lookup | Exact entity/member lookup with pinned roots | New public | LINKED/projection blocked |
| D-04 | M08→M05/M06 | Oracle/minimal binding | Review outcome + owner apply receipt | New public | Human successor blocked |
| D-05 | M01→M06 | command/status/snapshot V1 | V2 generation/roles/wait/fence/completion | New major, V1 continues | Rework/final mode blocked |
| D-06 | M01 DAG→M06 | all branches depend M04 | M04-only or M04+M05 by profile | New snapshot version | Preflight must fail on missing deps |
| D-07 | M08 intake→producers | no early intake | Early durable ReviewIntake + reevaluation handshake | New public/state | Deadlock otherwise |
| D-08 | M06→M07 | no semantic public output | accepted/human-reviewed reader/disposition | New M06 v1 | semantic text disabled |
| D-09 | M06→M08 | no semantic batch | exact sealed batch/artifact/evidence reader | New M06 v1 | M08 cannot gate M06 |
| D-10 | M08 publication→M01/L5 | V2 ack/capability | final manifest/receipt V3 + completion event | Additive V3 | M06 remains intermediate |

## Resolutions and remaining gates

Resolved: `011` is next canonical spec; M05 remains identity authority; M06 model scope remains in
spec although rule-only comes first; M06 acceptance never equals M08 publication.

Remaining items are dependency/configuration gates, not clarification questions: model/tokenizer
digests, credentials, schema assignments and calibration receipts must be operator-supplied and
fail closed; M01/M04/M05/M08 deltas are not implemented; real-model quality and final publication
remain `UNVERIFIED/BLOCKED`.

