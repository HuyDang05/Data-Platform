import type {ReactNode} from 'react';
import {createBrowserRouter, Link, Navigate, useParams, type RouteObject} from 'react-router-dom';
import {AppShell} from './shell/AppShell';
import {NAV_ITEMS} from './shell/navigation';
import {PageHeader, ScreenPlaceholder} from '../shared/ui/PageHeader';
import {DashboardPage} from '../features/dashboard/DashboardPage';
import {ConnectorCatalogPage} from '../features/connectors/ConnectorCatalogPage';
import {ConnectorDetailPage} from '../features/connectors/ConnectorDetailPage';
import {SourceListPage} from '../features/sources/SourceListPage';
import {SourceCreatePage} from '../features/sources/SourceCreatePage';
import {SourceDetailPage} from '../features/sources/SourceDetailPage';
import {
  ApprovalDetailPage, ApprovalListPage, AssetDetailPage, AssetExplorerPage,
  AuditPage, RunDetailPage, RunListPage,
} from '../features/operations/OperationalPages';
import {Layer2OverviewPage, Layer2RunDetailPage, Layer2RunListPage} from '../features/layer2/Layer2Pages';
import {M05EntityDetailPage} from '../features/layer2/m05/EntityDetailPage';
import {M05ResultsPage} from '../features/layer2/m05/EntityResultsPage';
import {M06ResultsPage} from '../features/layer2/m06/SemanticResultsPage';
import {M07ResultsPage} from '../features/layer2/m07/ChunkingResultsPage';
import {M08ResultsPage} from '../features/layer2/m08/QualityResultsPage';
import {Layer2EntityResolutionPage} from '../features/layer2/EntityResolutionPage';
import {Layer2PlatformHealthPage} from '../features/layer2/PlatformHealthPage';
import {Layer2NormalizationPage} from '../features/layer2/NormalizationPage';
import {Layer2M04OutputPage} from '../features/layer2/M04OutputPage';

/** A route whose new screen is not built yet: page header + honest placeholder. */
function Pending({screen, title, overline}: {screen: string; title: string; overline?: string}) {
  const item = NAV_ITEMS.find(candidate => candidate.screen === screen);
  return (
    <>
      <PageHeader overline={overline} title={title} />
      <ScreenPlaceholder code={screen} title="Màn hình đang được dựng" icon={item?.icon} />
    </>
  );
}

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
    {index: true, element: <DashboardPage />},
    page('settings', <Pending screen="G-03" title="Thiết lập" />),

    // L5-M02 — interim: legacy pages on real data until the new screens land
    page('sources', <SourceListPage />),
    page('sources/new', <SourceCreatePage />),
    page('sources/connectors', <ConnectorCatalogPage />),
    page('sources/connectors/:connectorKey', <ConnectorDetailPage />),
    page('sources/assets', <AssetExplorerPage />),
    page('sources/assets/:assetId', <AssetDetailPage />),
    page('sources/runs', <RunListPage />),
    page('sources/runs/:runId', <RunDetailPage />),
    page('sources/approvals', <ApprovalListPage />),
    page('sources/approvals/:candidateId', <ApprovalDetailPage />),
    page('sources/:sourceId', <SourceDetailPage />),

    // L5-M03 — pipeline operations
    page('pipeline', <Layer2OverviewPage />),
    page('pipeline/runs', <Layer2RunListPage />),
    page('pipeline/runs/:runId', <Layer2RunDetailPage />),
    page('pipeline/stages', <Layer2EntityResolutionPage />),
    page('pipeline/normalization', <Layer2NormalizationPage />),
    page('pipeline/m04-outputs', <Layer2M04OutputPage />),

    // L5-M03 — processing outputs
    page('outputs/entities', <M05ResultsPage />),
    page('outputs/entities/:entityId', <M05EntityDetailPage />),
    page('outputs/documents/:assetId', <Pending screen="M03-08" title="Hồ sơ tài liệu" overline="Kết quả xử lý · L2-M05 / L2-M06" />),
    page('outputs/semantics', <M06ResultsPage />),
    page('outputs/chunks', <M07ResultsPage />),

    // L5-M05 — quality & review
    page('quality', <M08ResultsPage />),
    page('quality/reports/:reportId', <Pending screen="M05-02" title="Báo cáo chất lượng" overline="L5-M05 · Data Quality & Review" />),
    page('quality/review', <Pending screen="M05-03" title="Review Workspace" overline="L5-M05 · Data Quality & Review" />),

    // L5-M04 — catalog & retrieval
    page('catalog', <Pending screen="M04-01" title="Data Catalog" overline="L5-M04 · Data Catalog & Lineage" />),
    page('catalog/manifests/:manifestId', <Pending screen="M04-02" title="Chi tiết Manifest" overline="L5-M04 · Data Catalog & Lineage" />),
    page('catalog/lineage', <Pending screen="M04-03" title="Lineage" overline="L5-M04 · Data Catalog & Lineage" />),
    page('catalog/storage', <Pending screen="M04-04" title="Đồng bộ Layer 3" overline="L5-M04 · Data Catalog & Lineage" />),
    page('catalog/query', <Pending screen="M04-05" title="Knowledge Query" overline="L5-M04 · Tra cứu qua Layer 4" />),

    // Monitoring & governance
    page('monitoring/health', <Layer2PlatformHealthPage />),
    page('monitoring/alerts', <Pending screen="M03-06" title="Cảnh báo & Lỗi" overline="Giám sát" />),
    page('governance/policies', <Pending screen="M06-01" title="Policy Center" overline="L5-M06 · Governance Policy" />),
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
