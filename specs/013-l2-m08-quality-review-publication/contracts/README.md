# L2-M08 design contracts

Các schema Draft 2020-12 này khóa boundary cho PLAN/TASKS; trạng thái là `PROPOSED/DRAFT`, chưa phải
runtime contract đã publish.

| File | Boundary |
| --- | --- |
| `quality-v1.schema.json` | Quality result/report and gate semantics |
| `review-workflow-v1.schema.json` | Human task/lease/decision/effect/wait-set |
| `review-owner-bridge-v2.schema.json` | Breaking-safe owner requirement/outcome/receipt bridge |
| `artifact-manifest-v1.schema.json` | Accepted-view manifest/groups/entries/omissions/lifecycle |
| `publication-v3.schema.json` | Final durable commit and exact receipts |
| `events-v1.schema.json` | Reference-only M08 event envelope/payload |
| `management-v2.openapi.yaml` | Trusted management quality/review/manifest HTTP surface |

V1 review DTO và publication V2 hiện có phải tiếp tục pass compatibility tests. V2 owner bridge là
delta mới, không sửa strict V1. `PublicationAcknowledgementV2` không tương thích
`ArtifactReceiptV3`. Runtime Pydantic/schema parity, positive/negative examples và OpenAPI management
v2 được hoàn thiện ở implementation; PLAN này không promote maturity.
