# Quickstart: L5-M02 Management Web Application

## Prerequisites

- Node.js 23.7.0 and npm 10.9.2
- Python environment prepared per `docs/runbooks/local-development.md`

## Install and generate

```powershell
Set-Location frontend/management-web-app
npm ci
npm run generate:api
npm run check:api
```

## Run locally

Start the main FastAPI API on port 8000, then:

```powershell
Set-Location frontend/management-web-app
npm run dev
```

Open `http://127.0.0.1:5173/dashboard`. Vite proxies only `/api/management` to the local API.

## Verify

```powershell
npm run typecheck
npm run lint
npm run test
npm run test:a11y
npm run test:e2e
npm run build
```

Expected: Dashboard, Connector Catalog and Connector Detail pass; the catalog shows 15 entries;
browser evidence contains only management GET requests and screenshots are written under
`integration/layer5/evidence/screenshots/`.

## Rollback

Stop serving `frontend/management-web-app/dist` and restore the previous static root
`frontend/management-console`. Do not delete either directory and do not run data migrations or
modify Layer 1 state. Only one directory may be selected as the production frontend root at a time.
