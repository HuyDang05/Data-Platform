# Thiết kế kỹ thuật: L5-M02 — Management Web Application (Control Plane, các màn L5-M02…M07)

> **Tài liệu as-built**, cập nhật 2026-12-03 theo mã nguồn hiện tại. Khi tài liệu và mã nguồn khác nhau, mã nguồn và test là chuẩn.
>
> Mã nguồn: [`src/frontend/management-web-app/src`](../../src/frontend/management-web-app/src) · Hợp đồng: [`contracts/`](contracts/)
> · Tài liệu khác của module: [spec](spec.md) · [plan](plan.md) · [data-model](data-model.md) · [quickstart](quickstart.md) · [research](research.md)

## 1. Kiến trúc

```text
app/        router, AuthGate (cổng đăng nhập), shell (sidebar có khóa theo quyền, topbar + menu tài khoản, command palette, thông báo)
modules/<nhóm>/  trang + model thuần (hàm dễ kiểm thử) + test
shared/     api (http, routes, schema Zod), ui, theme, preferences, labels, status
```

## 2. Cấu trúc mã nguồn

```text
src/frontend/management-web-app/src/
  (gốc)                              main, vite-env.d
  app/                               AuthGate, providers, router
  app/shell/                         AppShell, CommandPalette, navigation, NotificationCenter, shortcuts, useShellData
  modules/administration/access-control/  access-control.model, AccessControlPage
  modules/administration/audit/      audit.model, AuditPage
  modules/administration/policies/   policies.model, PoliciesPage
  modules/administration/settings/   SettingsPage
  modules/auth/login/                LoginPage
  modules/catalog/lineage/           lineage.model, LineagePage
  modules/catalog/manifest/          manifest.model, ManifestPage
  modules/catalog/overview/          CatalogPage, overview.model
  modules/catalog/query/             answer.model, AnswerView, AuditPanel, DocumentsView, DossierView, LineageView, OriginLine, query.model, QueryPage, RelationGraphView, RelationsView, resultView, useOrigins
  modules/catalog/storage/           storage.model, StoragePage
  modules/monitoring/alerts/         alerts.model, alertsFeeds, AlertsPage
  modules/monitoring/health/         health.model, HealthPage
  modules/outputs/chunks/            chunks.model, ChunksPage
  modules/outputs/entities/          entities.model, EntitiesPage
  modules/outputs/profile/           profile.model, ProfilePage
  modules/outputs/semantics/         semantics.model, SemanticsPage
  modules/overview/command-center/   command-center.model, CommandCenterPage
  modules/processing/overview/       overview.model, PipelinePage
  modules/processing/run-detail/     run-detail.model, RunDetailPage
  modules/processing/runs/           ProcessingRunsPage, RunCommandDialog, runs.model
  modules/processing/stages/         stages.model, StagesPage
  modules/quality/dashboard/         dashboard.model, QualityPage
  modules/quality/report/            QualityReportPage, report.model
  modules/quality/review/            PublishPanel, review.model, ReviewPage
  modules/sources/approvals/         approvals.model, ApprovalsPage
  modules/sources/assets/            assets.model, AssetsPage
  modules/sources/connectors/        ConnectorCatalogPage
  modules/sources/detail/            detail.model, SourceDetailPage
  modules/sources/list/              list.model, SourceListPage
  modules/sources/validation-runs/   RunsPage, validation-runs.model
  modules/sources/wizard/            SourceNewPage, wizard.model
  shared/                            format
  shared/api/                        access, controlPlane, entityCard, errors, failure, http, index, layer3Summary, polling, queries, routes, schemas, session, SessionProvider
  shared/connectors/                 connectors.model
  shared/labels/                     entityLabels, platformLabels
  shared/preferences/                localStore, preferences
  shared/status/                     statusMap
  shared/theme/                      ThemeProvider
  shared/ui/                         Icon, iconPaths, IdChip, NotConfiguredState, PageHeader, Pager, StatusBadge, useAutoDismiss
  shared/ui/connectors/              connectorIconData, ConnectorLogo
```

## 3. Luồng xử lý chính

Trang → TanStack Query → `shared/api` (Zod kiểm phản hồi) → gateway.

Đăng nhập: `LoginPage` → `POST /auth/login` → lưu token vào session (`Authorization: Bearer`) và hồ sơ
quyền vào `SessionProvider` → `AuthGate` mở shell. `useSession().can(action)` / `canView(screen)` đọc
hồ sơ đó (chế độ không đăng nhập: bảng `COMMAND_ROLES`). `QueryClient` làm mới `auth-me` khi gặp
`FEATURE_LOCKED`.

## 4. Giao diện lập trình

Web app không phục vụ API; danh sách route gọi nằm ở `src/frontend/management-web-app/src/shared/api/routes.ts`, riêng các route đăng nhập và Access Control ở `shared/api/access.ts`.

## 5. Công nghệ

- React 19, TypeScript 5.9, Vite 7
- Ant Design 6, TanStack Query 5, React Router 7, Zod, Recharts
- Vitest, Testing Library, axe-core
- Node `^20.19`, `^22.13` hoặc `>=24`

## 6. Cấu hình

Vite proxy `/api/management` và `/health` tới `127.0.0.1:8000` (`MANAGEMENT_API_TARGET` để đổi). Danh tính: đăng nhập khi gateway ở chế độ `accounts` (launcher đặt); nếu không, chỉnh header phát triển ở **Settings** (`/settings`).

## 7. Quyết định thiết kế

- **Model thuần tách khỏi component** để kiểm thử nhanh. - **Zod ở biên API** để phát hiện lệch hợp đồng. - **Trình duyệt chỉ nói với gateway.** - **Khóa ở console chỉ là phản ánh:** quyết định cuối cùng do gateway; console chỉ ẩn/khóa để người dùng không bấm vào lệnh chắc chắn bị từ chối.

## 8. Phụ thuộc

- Dùng: L5-M01.
