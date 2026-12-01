# Thiết kế kỹ thuật: L5-M02 — Management Web Application (Control Plane, các màn L5-M02…M07)

> **Tài liệu as-built**, cập nhật 2026-12-01 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`frontend/management-web-app/src`](../../frontend/management-web-app/src) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
app/        router, shell (sidebar, topbar, command palette, thông báo)
modules/<nhóm>/  trang + model thuần (hàm dễ kiểm thử) + test
shared/     api (http, routes, schema Zod), ui, theme, preferences, labels, status
```

## 2. Cấu trúc mã nguồn

```text
frontend/management-web-app/src/
  app/                         providers, router
  app/shell/                   AppShell, CommandPalette, NotificationCenter, navigation, shortcuts, useShellData
  modules/catalog/             AnswerView, AuditPanel, CatalogPage, DocumentsView, DossierView, LineagePage, LineageView, ManifestPage, OriginLine, QueryPage, RelationGraphView, RelationsView, StoragePage, answerModel, catalogModel, lineageModel, manifestModel, queryModel, resultView, storageModel, useOrigins
  modules/connectors/          ConnectorCatalogPage
  modules/governance/          PoliciesPage, policiesModel
  modules/monitoring/          AlertsPage, AuditPage, HealthPage, alertsFeeds, alertsModel, auditModel, healthModel
  modules/outputs/             ChunksPage, EntitiesPage, ProfilePage, SemanticsPage, chunksModel, entitiesModel, profileModel, semanticsModel
  modules/overview/            CommandCenterPage, overviewModel
  modules/pipeline/            PipelinePage, ProcessingRunsPage, RunCommandDialog, RunDetailPage, StagesPage, pipelineModel, processingRunsModel, runDetailModel, stagesModel
  modules/quality/             PublishPanel, QualityPage, QualityReportPage, ReviewPage, qualityModel, reportModel, reviewModel
  modules/settings/            SettingsPage
  modules/sources/             ApprovalsPage, AssetsPage, RunsPage, SourceDetailPage, SourceListPage, SourceNewPage, approvalsModel, assetsModel, detailModel, runsModel, sourcesModel, wizardModel
  shared/api/                  SessionProvider, controlPlane, entityCard, errors, failure, http, index, layer3Summary, polling, queries, routes, schemas, session
  shared/connectors/           connectorsModel
  shared/labels/               entityLabels, platformLabels
  shared/preferences/          localStore, preferences
  shared/status/               statusMap
  shared/theme/                ThemeProvider
  shared/ui/                   ConnectorLogo, Icon, IdChip, NotConfiguredState, PageHeader, Pager, StatusBadge, connectorIconData, iconPaths, useAutoDismiss
```

## 3. Luồng xử lý chính

Trang → TanStack Query → `shared/api` (Zod kiểm phản hồi) → gateway.

## 4. Giao diện lập trình

Web app không phục vụ API; danh sách route gọi nằm ở `frontend/management-web-app/src/shared/api/routes.ts`.

## 5. Công nghệ

- React 19, TypeScript 5.9, Vite 7
- Ant Design 6, TanStack Query 5, React Router 7, Zod, Recharts
- Vitest, Testing Library, axe-core
- Node `^20.19`, `^22.13` hoặc `>=24`

## 6. Cấu hình

Vite proxy `/api/management` và `/health` tới `127.0.0.1:8000` (`MANAGEMENT_API_TARGET` để đổi). Danh tính chỉnh ở **Settings** (`/settings`).

## 7. Quyết định thiết kế

- **Model thuần tách khỏi component** để kiểm thử nhanh. - **Zod ở biên API** để phát hiện lệch hợp đồng. - **Trình duyệt chỉ nói với gateway.**

## 8. Phụ thuộc

- Dùng: L5-M01.
