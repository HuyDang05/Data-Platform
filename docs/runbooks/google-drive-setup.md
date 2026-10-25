# Google Drive metadata connector setup

Status: release-candidate setup. Production activation remains fail-closed until the live
acceptance evidence in `layer1-live-acceptance.md` is signed off.

## Prepare a least-privilege service account

1. In the project owner's Google Cloud project, enable the Google Drive API.
2. Create a dedicated service account. Do not grant project-wide editor/owner roles.
3. Create a JSON key only for this account and download it to a user-controlled location outside
   the repository.
4. Share only the acceptance root folder (or Shared Drive) with the service-account email as
   Viewer. For a Shared Drive, record its stable drive ID.
5. Prepare a nested folder containing PDF, DOCX, TXT, an unsupported file, an image, a
   Google-native document and a shortcut. Add enough files for pagination if available.

The connector requests metadata fields only. It must not call Drive download/export/media APIs and
must never store file content, service-account JSON or private-key material in candidates, logs,
screenshots or evidence.

## Configure and run locally

Start the management stack as described in `local-development.md`. Enable the runtime only for the
development/test Compose invocation, then leave the credential entry to the UI:

```powershell
$env:DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME = "true"
.venv\Scripts\python.exe scripts/dev.py up --profile development
```

The Compose default remains `false`; this command does not enable Google Drive in production. In
the UI:

1. Open **Connectors → Google Drive → Tạo nguồn**.
2. Paste or upload the service-account JSON once. The review step must show only masked identity
   information; after submit, the browser must not retain or render the private key.
3. Enter the root folder IDs, optional Shared Drive ID and optional MIME allow-list.
4. Create the DRAFT source, then explicitly choose **Validate** and **Discover**.

Expected discovery hierarchy is drive/root → folder → file. Folder is a container, never a file
asset. Stable provider IDs drive identity; path and name are display metadata. PDF, DOCX and TXT are
`ELIGIBLE`; unknown/confirmable metadata and shortcuts are `NEEDS_REVIEW`; native Docs, images,
CSV/spreadsheets/dumps and other unsupported data are `OUT_OF_SCOPE`. Trashed items appear only in
metrics. Eligibility means handoff-ready metadata, not content inspection.

## Revoke and clean up

Disable the source, verify its read reference becomes unavailable/expired, remove the folder share,
and revoke/delete the service-account key in Google Cloud. Do not delete durable audit, candidate,
manifest or checkpoint records. Record the revocation time and resulting safe error in evidence.

