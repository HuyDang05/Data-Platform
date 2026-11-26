# MongoDB Atlas onboarding from the Management UI

The application owns source configuration and credential storage. An operator enters the Atlas
credential once in the browser; the backend encrypts it below the configured `secret_root` and M01
stores only an opaque credential UUID. The browser, source projection, logs and discovery artefacts
must never contain the password.

## Atlas prerequisites

These are provider-side controls and therefore must be prepared in Atlas itself:

1. Create a database user with read-only metadata access to the target database.
2. Add the machine running the Data Platform worker to Atlas Network Access.
3. Copy only the SRV hostname, for example `cluster0.xxxxx.mongodb.net`. Do not paste
   `mongodb+srv://`, a username, a password or query parameters into the hostname field.

## Start the local system

From `D:\PROJECT\Data Platform`, make sure PostgreSQL and Redis described by `.env` are running,
then execute:

```powershell
.venv\Scripts\python.exe scripts\dev_management.py
```

The command supplies local build identity automatically, migrates the database, and starts the API,
durable worker and Vite application. Open `http://127.0.0.1:5173/sources/connectors`.

If port 8000 or 5173 is already occupied, the launcher stops with a clear stale-runtime message.
Return to the previous `dev_management.py` terminal, press Ctrl+C, and run the command again. Do not
continue against an older API process because its in-memory code does not update with source files.

## Create and validate the source

1. Open **Connector → MongoDB → Tạo nguồn với connector này**, or **Nguồn dữ liệu → Tạo nguồn**.
2. Enter a unique source key, display name and technical owner.
3. Enter the Atlas database username, password and authentication database (normally `admin`).
4. Enter the credential-free SRV hostname, target database and optional collection include/exclude
   patterns.
5. Review the masked configuration and create the source.
6. On source detail, choose **Validate**. Wait until the durable run reaches `SUCCEEDED`.
7. Choose **Discover**. The action is enabled only after successful validation. Collection,
   validator and index metadata then appears on the source detail asset tab and on **Asset** (`/sources/assets`).

Refreshing a page never launches work. A queued/running operation is read back from PostgreSQL and
continues in the worker. Provider failures are reported using safe codes such as
`L1-CREDENTIAL-FAILED`, `L1-PROVIDER-TIMEOUT` or `L1-PROVIDER-FAILED`.

## Rollback

Stop the new processes and redeploy the previous management web-app build.
Do not delete the encrypted credential directory, source rows or M03 run history. Rollback does not
require changing Atlas credentials; revoke the Atlas database user separately only when the source
must lose access.
