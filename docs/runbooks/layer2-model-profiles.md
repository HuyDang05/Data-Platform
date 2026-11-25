# P5 backend model and cross-source runbook

This runbook is bounded to a test tenant and two explicitly supplied published assets. The example
profiles are templates only: their `.invalid` endpoints, placeholder digests and paths are not a
configured model. Never put a token or model bytes in a profile, command, report or environment
variable; profiles point to a secret file below their declared `secret_root`.

## 1. Supply and pin configuration

Create operator-owned profile files from `config-examples/p5`, replace every placeholder, and
calculate each file checksum after the final edit:

```powershell
$env:M06_REAL_MODEL_PROFILE = 'C:\operator-config\m06-profile.json'
$env:M06_REAL_MODEL_PROFILE_SHA256 = (Get-FileHash -Algorithm SHA256 $env:M06_REAL_MODEL_PROFILE).Hash.ToLowerInvariant()
$env:M07_REAL_EMBEDDING_PROFILE = 'C:\operator-config\m07-profile.json'
$env:M07_REAL_EMBEDDING_PROFILE_SHA256 = (Get-FileHash -Algorithm SHA256 $env:M07_REAL_EMBEDDING_PROFILE).Hash.ToLowerInvariant()
.venv\Scripts\python.exe scripts\preflight_layer2_models.py
```

Preflight exit `0` means both profiles, artifact digests, HTTPS allowlists and non-empty secret-file
references validate. Exit `2` is invalid configuration; exit `3` is missing configuration. It does
not call a provider and does not claim model acceptance.

The gateway must implement `DATA_PLATFORM_MODEL_GATEWAY_V1`. M07 accepts two bounded operations:

- `tokenize`: returns `tokenizer_fingerprint`, integer `token_ids` and Unicode code-point offsets;
- `embed`: returns the exact `profile_fingerprint` and one `{item_id, values}` per requested item.

No alias such as `latest`, inferred dimension or unpinned tokenizer is accepted.

## 2. Real embedding smoke

```powershell
.venv\Scripts\pytest.exe tests\layer2\integration\chunking_embedding\test_real_embedding_smoke.py -q --no-cov
```

When configured, this calls the real gateway with one synthetic sentence, checks exact tokenizer
fingerprint, response identity, configured dimension, finite/non-zero/L2-normalized FLOAT32_LE
vector and checksum, then commits a safe descriptor to M07 SQL and reads it after engine restart.
Missing profile is one explicit skip. A configured but invalid profile or response is a failure.

## 3. M06 model smoke and limits

Run M06 only after the profile's context/policy/schema/calibration roots exist in the authorized
registry and the gateway supports the pinned generator and critic protocol. The existing bounded
runner enforces one generator call for `SINGLE_AGENT`, at most four shared calls, a 60-second
deadline, allowlisted read tools, token ceilings and conservative uncertain-provider accounting.

Until an approved profile and calibration receipt are supplied, verify only RULE_ONLY separately:

```powershell
.venv\Scripts\pytest.exe tests\layer2\e2e\checkpoints\test_cp_l2_04_m06_boundary.py -q --no-cov
```

RULE_ONLY success must not be reported as real generator or critic acceptance.

## 4. Journey A — MongoDB published asset

Required operator inputs: test organization, a read-only Layer 1 published MongoDB asset reference,
its source manifest/root and an enabled M01 workflow snapshot containing M02→M04→M05→M06→M08.
Submit through the management/public source-run API, then let the normal outbox, broker and workers
advance the run. Do not call owner domain functions or insert final outputs. Record only run ID,
source-manifest root, generation, step/output/evidence roots, review receipt if applicable and final
manifest/receipt root. A required evidence failure must finish without a visible published head.

## 5. Journey B — Drive document asset

Required operator inputs: test organization, an eligible read-only Layer 1 Drive PDF text-layer,
DOCX or TXT published asset, source manifest/root and an M01 snapshot containing
M03→M04→M06→M07→M08. M07 must resolve the configured REAL_MODEL profile. Submit and observe only
through the same public run/status/review APIs and normal workers. The final manifest must bind the
real embedding descriptor and V3 durable receipt set; `COMMITTED` is not `PUBLISHED`.

For a cross-source context, first run each source's own ingestion/normalization path and then create
the context set through its authorized interface. Never assume unrelated sources share a run.

## 6. Restart/cache check and cleanup

After a successful bounded smoke, restart the model worker and repeat the same profile/input. Verify
the profile digest is unchanged, the durable descriptor remains readable and a validated cache hit
does not create another provider effect. Record measured elapsed time and provider usage; do not
invent performance thresholds.

```powershell
Remove-Item Env:M06_REAL_MODEL_PROFILE -ErrorAction SilentlyContinue
Remove-Item Env:M06_REAL_MODEL_PROFILE_SHA256 -ErrorAction SilentlyContinue
Remove-Item Env:M07_REAL_EMBEDDING_PROFILE -ErrorAction SilentlyContinue
Remove-Item Env:M07_REAL_EMBEDDING_PROFILE_SHA256 -ErrorAction SilentlyContinue
```
