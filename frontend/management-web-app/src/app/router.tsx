import type {ReactNode} from 'react';
import {createBrowserRouter, Link, Navigate, useParams, type RouteObject} from 'react-router-dom';
import {AppShell} from './shell/AppShell';
import {PageHeader, ScreenPlaceholder} from '../shared/ui/PageHeader';
import {SettingsPage} from '../modules/settings/SettingsPage';
import {CommandCenterPage} from '../modules/overview/CommandCenterPage';
import {ConnectorCatalogPage} from '../modules/connectors/ConnectorCatalogPage';
import {ConnectorDetailPage} from '../features/connectors/ConnectorDetailPage';
import {SourceListPage} from '../modules/sources/SourceListPage';
import {ApprovalsPage} from '../modules/sources/approvals/ApprovalsPage';
import {AssetsPage} from '../modules/sources/assets/AssetsPage';
import {RunsPage} from '../modules/sources/runs/RunsPage';
import {SourceNewPage} from '../modules/sources/wizard/SourceNewPage';
import {SourceDetailPage} from '../modules/sources/detail/SourceDetailPage';
import {AuditPage} from '../modules/monitoring/audit/AuditPage';
import {AlertsPage} from '../modules/monitoring/alerts/AlertsPage';
import {HealthPage} from '../modules/monitoring/health/HealthPage';
import {StagesPage} from '../modules/pipeline/stages/StagesPage';
import {PipelinePage} from '../modules/pipeline/overview/PipelinePage';
import {ProcessingRunsPage} from '../modules/pipeline/runs/ProcessingRunsPage';
import {RunDetailPage} from '../modules/pipeline/run-detail/RunDetailPage';
import {ProfilePage} from '../modules/outputs/profile/ProfilePage';
import {EntitiesPage} from '../modules/outputs/entities/EntitiesPage';
import {SemanticsPage} from '../modules/outputs/semantics/SemanticsPage';
import {ChunksPage} from '../modules/outputs/chunks/ChunksPage';
import {QualityPage} from '../modules/quality/dashboard/QualityPage';
import {QualityReportPage} from '../modules/quality/report/QualityReportPage';
import {ReviewPage} from '../modules/quality/review/ReviewPage';
import {CatalogPage} from '../modules/catalog/overview/CatalogPage';
import {ManifestPage} from '../modules/catalog/manifest/ManifestPage';
import {LineagePage} from '../modules/catalog/lineage/LineagePage';
import {StoragePage} from '../modules/catalog/storage/StoragePage';
import {QueryPage} from '../modules/catalog/query/QueryPage';
import {PoliciesPage} from '../modules/governance/policies/PoliciesPage';
import {Layer2NormalizationPage} from '../features/layer2/NormalizationPage';
import {Layer2M04OutputPage} from '../features/layer2/M04OutputPage';

function NotFound() {
  return (
    <>
      <PageHeader title="Không tìm thấy trang" description="Địa chỉ này không có trong Control Plane." />
      <ScreenPlaceholder code="404" title="Không tìm thấy trang" description="Kiểm tra lại đường dẫn hoặc dùng ô tìm kiếm (⌘K)." />
      <Link to="/">Về Tổng quan hệ thống</Link>
    </>
  );
}

/** Redirect an old route with params to its new path (links in old evidence keep working). */
function RedirectWith({to}: {to: (params: Record<string, string | undefined>) => string}) {
  const params = useParams();
  return <Navigate to={to(params)} replace />;
}

const redirect = (path: string, to: string): RouteObject => ({path, element: <Navigate to={to} replace />});
const redirectWith = (path: string, to: (params: Record<string, string | undefined>) => string): RouteObject => ({path, element: <RedirectWith to={to} />});
const page = (path: string, element: ReactNode): RouteObject => ({path, element});

export const routes: RouteObject[] = [
  {path: '/', element: <AppShell />, children: [
    // G-01 / G-02 / G-03
    {index: true, element: <CommandCenterPage />},
    page('settings', <SettingsPage />),

    // L5-M02 — interim: legacy pages on real data until the new screens land
    page('sources', <SourceListPage />),
    page('sources/new', <SourceNewPage />),
    page('sources/connectors', <ConnectorCatalogPage />),
    page('sources/connectors/:connectorKey', <ConnectorDetailPage />),
    page('sources/assets', <AssetsPage />),
    page('sources/assets/:assetId', <AssetsPage />),
    page('sources/runs', <RunsPage />),
    page('sources/runs/:runId', <RunsPage />),
    page('sources/approvals', <ApprovalsPage />),
    page('sources/approvals/:candidateId', <ApprovalsPage />),
    page('sources/:sourceId', <SourceDetailPage />),

    // L5-M03 — pipeline operations
    page('pipeline', <PipelinePage />),
    page('pipeline/runs', <ProcessingRunsPage />),
    page('pipeline/runs/:runId', <RunDetailPage />),
    page('pipeline/stages', <StagesPage />),
    page('pipeline/normalization', <Layer2NormalizationPage />),
    page('pipeline/m04-outputs', <Layer2M04OutputPage />),

    // L5-M03 — processing outputs
    page('outputs/entities', <EntitiesPage />),
    page('outputs/entities/:entityId', <ProfilePage />),
    page('outputs/documents/:assetId', <ProfilePage />),
    page('outputs/semantics', <SemanticsPage />),
    page('outputs/chunks', <ChunksPage />),

    // L5-M05 — quality & review
    page('quality', <QualityPage />),
    page('quality/reports/:reportId', <QualityReportPage />),
    page('quality/review', <ReviewPage />),

    // L5-M04 — catalog & retrieval
    page('catalog', <CatalogPage />),
    page('catalog/manifests/:manifestId', <ManifestPage />),
    page('catalog/lineage', <LineagePage />),
    page('catalog/storage', <StoragePage />),
    page('catalog/query', <QueryPage />),

    // Monitoring & governance
    page('monitoring/health', <HealthPage />),
    page('monitoring/alerts', <AlertsPage />),
    page('governance/policies', <PoliciesPage />),
    page('audit', <AuditPage />),

    // Legacy routes (README §3) → new routes, kept for one release.
    redirect('dashboard', '/'),
    redirect('connectors', '/sources/connectors'),
    redirectWith('connectors/:connectorKey', params => `/sources/connectors/${params.connectorKey ?? ''}`),
    redirect('assets', '/sources/assets'),
    redirectWith('assets/:assetId', params => `/sources/assets/${params.assetId ?? ''}`),
    redirect('operations/runs', '/sources/runs'),
    redirectWith('operations/runs/:runId', params => `/sources/runs/${params.runId ?? ''}`),
    redirect('approvals', '/sources/approvals'),
    redirectWith('approvals/:candidateId', params => `/sources/approvals/${params.candidateId ?? ''}`),
    redirect('layer2', '/pipeline'),
    redirect('layer2/runs', '/pipeline/runs'),
    redirectWith('layer2/runs/:runId', params => `/pipeline/runs/${params.runId ?? ''}`),
    redirect('layer2/entity-resolution', '/pipeline/stages'),
    redirect('layer2/m06', '/outputs/semantics'),
    redirect('layer2/m07', '/outputs/chunks'),
    redirect('layer2/m08', '/quality'),
    redirect('layer2/entities', '/outputs/entities'),
    redirectWith('layer2/entities/:entityId', params => `/outputs/entities/${params.entityId ?? ''}`),
    redirect('layer2/platform-health', '/monitoring/health'),
    redirect('layer2/normalization', '/pipeline/normalization'),
    redirect('layer2/m04-outputs', '/pipeline/m04-outputs'),
    redirect('layer2/semantics', '/outputs/semantics'),
    redirect('layer2/chunks', '/outputs/chunks'),
    redirect('layer2/reviews', '/quality/review'),
    redirect('layer2/reviews/:taskId', '/quality/review'),
    redirect('layer2/publication', '/catalog'),
    {path: '*', element: <NotFound />},
  ]},
];

export const router = createBrowserRouter(routes);
