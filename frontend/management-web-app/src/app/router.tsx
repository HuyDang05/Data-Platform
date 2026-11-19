import {Button, Result} from 'antd';
import {createBrowserRouter, Link, Navigate} from 'react-router-dom';
import {AppShell} from './AppShell';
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
import {Layer2NormalizationPage} from '../features/layer2/NormalizationPage';
import {Layer2M04OutputPage} from '../features/layer2/M04OutputPage';
import {Layer2EntityResolutionPage} from '../features/layer2/EntityResolutionPage';
import {Layer2PlatformHealthPage} from '../features/layer2/PlatformHealthPage';
import {QualityPublicationPage, ReviewQueuePage, ReviewTaskPage, SemanticChunkPage} from '../features/layer2/QualityPages';

function NotFound() {
  return <Result status="404" title="Không tìm thấy trang" subTitle="Địa chỉ này chưa tồn tại trong Management Web App." extra={<Link to="/dashboard"><Button type="primary">Về tổng quan</Button></Link>} />;
}

export const router = createBrowserRouter([
  {path: '/', element: <AppShell />, children: [
    {index: true, element: <Navigate to="/dashboard" replace />},
    {path: 'dashboard', element: <DashboardPage />},
    {path: 'connectors', element: <ConnectorCatalogPage />},
    {path: 'connectors/:connectorKey', element: <ConnectorDetailPage />},
    {path: 'sources', element: <SourceListPage />},
    {path: 'sources/new', element: <SourceCreatePage />},
    {path: 'sources/:sourceId', element: <SourceDetailPage />},
    {path: 'assets', element: <AssetExplorerPage />},
    {path: 'assets/:assetId', element: <AssetDetailPage />},
    {path: 'operations/runs', element: <RunListPage />},
    {path: 'operations/runs/:runId', element: <RunDetailPage />},
    {path: 'layer2', element: <Layer2OverviewPage />},
    {path: 'layer2/runs', element: <Layer2RunListPage />},
    {path: 'layer2/runs/:runId', element: <Layer2RunDetailPage />},
    {path: 'layer2/entities', element: <M05ResultsPage />},
    {path: 'layer2/entities/:entityId', element: <M05EntityDetailPage />},
    {path: 'layer2/m06', element: <M06ResultsPage />},
    {path: 'layer2/m07', element: <M07ResultsPage />},
    {path: 'layer2/m08', element: <M08ResultsPage />},
    {path: 'layer2/normalization', element: <Layer2NormalizationPage />},
    {path: 'layer2/m04-outputs', element: <Layer2M04OutputPage />},
    {path: 'layer2/entity-resolution', element: <Layer2EntityResolutionPage />},
    {path: 'layer2/platform-health', element: <Layer2PlatformHealthPage />},
    {path: 'layer2/semantics', element: <SemanticChunkPage kind="semantic" />},
    {path: 'layer2/chunks', element: <SemanticChunkPage kind="chunk" />},
    {path: 'layer2/reviews', element: <ReviewQueuePage />},
    {path: 'layer2/reviews/:taskId', element: <ReviewTaskPage />},
    {path: 'layer2/publication', element: <QualityPublicationPage />},
    {path: 'approvals', element: <ApprovalListPage />},
    {path: 'approvals/:candidateId', element: <ApprovalDetailPage />},
    {path: 'audit', element: <AuditPage />},
    {path: '*', element: <NotFound />},
  ]},
]);
