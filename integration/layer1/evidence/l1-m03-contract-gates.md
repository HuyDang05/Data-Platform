# L1-M03 contract gates

Status: **PASS FOR DRAFT CONTRACT VERIFICATION; NOT PUBLISHED**

- Observed: 2026-10-12 (Asia/Saigon)
- Base commit: `2ecbd33097464dbb50b3cf01e2c4346c6dd5ce91`
- Environment: Windows, Python 3.12.11, repository `.venv`

`python scripts/verify_contracts.py --json` passed with 31 schemas and 11 registry entries.
The M03 contract/model/OpenAPI/consumer-compatibility tests are part of the 45-test targeted run and
passed without skip or xfail. The 14 management operations, six event variants, strict models, local
references, examples, and M01/M02 compatibility mappings were exercised.

## Contract SHA-256 inventory

| Contract | SHA-256 |
| --- | --- |
| connector-read-reference-v1 | `130ab2463180bb379a1bb4a15a30df3d52afb50f04e910593d3c793b4bc8b7b2` |
| discovery-result-v1 | `93b5738849beff19f86c79d21bcb7e26ddb3b8bfa90faceab826909a1527c139` |
| event-envelope-v1 | `931977ad78641826618af0f4a7f7cf041e9b6ba0b2797b668600543c9e187110` |
| m03-publication-fact-v1 | `96cc269870764608e3e9cd992a3b7f41dde36582349ef3aa18245e3d0157b8da` |
| observed-health-v1 | `6d84e220fb5629efa93dbd67489c0f8536cd27343a533f07bab7ce01747d2479` |
| openapi-management-v1 | `45bb5ee6a1aec9812b48f150eb373cdd990237ddca29805a97f87b0e40c0449b` |
| problem-details-v2 | `172f2d27801ada00389a10fea4cd45665b1e66c878ff2ff18b5f326d2ed4a615` |
| reference-revoke-outcome-v2 | `d8fa2ff8bd98a6bc38d7aec3859f2c2d29247e3ac37b7709dbd936ed480c30b4` |
| source-manifest-v1 | `be72edff8fc19accead19e58e8e8bf46cf1da150a67c1dbf663956161c6cf0b0` |
| technical-discovery-page-v1 | `54778892f2f5ffec22d69629bf1ac849c35f52928caf039a289bda03f7b50f25` |
| validation-result-v1 | `a90d369670d6eb25d54623fd1e0468b54a6d3c70e767f59ad3bbbce46151654f` |

All M03-owned public contracts remain `DRAFT`; verification does not constitute publication or
consumer approval.
