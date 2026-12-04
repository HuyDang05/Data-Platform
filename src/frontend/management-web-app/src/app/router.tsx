import type {ComponentType} from 'react';
import {createBrowserRouter, Link, Navigate, useParams, type RouteObject} from 'react-router-dom';
import {AuthGate} from './AuthGate';
import {AppShell} from './shell/AppShell';
import {PageHeader, ScreenPlaceholder} from '../shared/ui/PageHeader';

function RouteFallback() {
  return <p role="status" aria-live="polite" style={{padding: 24}}>Loading…</p>;
}

function NotFound() {
  return (
    <>
      <PageHeader title="Page not found" description="This address does not exist on the platform." />
      <ScreenPlaceholder code="404" title="Page not found" description="Check the URL or use search (⌘K)." />
      <Link to="/">Back to Overview</Link>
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

/**
 * Every screen is its own chunk (recharts is only pulled in by the few screens
 * that draw charts). React Router keeps the current screen on display while the next
 * chunk loads, so the shell never flashes empty.
 */
const lazyRoute = <K extends string>(load: () => Promise<Record<K, ComponentType>>, name: K): Pick<RouteObject, 'lazy'> => ({
  lazy: async () => ({Component: (await load())[name]}),
});
const lazyPage = <K extends string>(path: string, load: () => Promise<Record<K, ComponentType>>, name: K): RouteObject => ({path, ...lazyRoute(load, name)});

export const routes: RouteObject[] = [
  // Sign-in (no registration: accounts are internal and issued by the administrator).
  {path: '/login', HydrateFallback: RouteFallback, ...lazyRoute(() => import('../modules/auth/login/LoginPage'), 'LoginPage')},
  {element: <AuthGate />, HydrateFallback: RouteFallback, children: [
  {path: '/', element: <AppShell />, HydrateFallback: RouteFallback, children: [
    // G-01 / G-02 / G-03
    {index: true, ...lazyRoute(() => import('../modules/overview/command-center/CommandCenterPage'), 'CommandCenterPage')},
    lazyPage('settings', () => import('../modules/administration/settings/SettingsPage'), 'SettingsPage'),

    // L5-M02 — sources & connectors
    lazyPage('sources', () => import('../modules/sources/list/SourceListPage'), 'SourceListPage'),
    lazyPage('sources/new', () => import('../modules/sources/wizard/SourceNewPage'), 'SourceNewPage'),
    lazyPage('sources/connectors', () => import('../modules/sources/connectors/ConnectorCatalogPage'), 'ConnectorCatalogPage'),
    lazyPage('sources/connectors/:connectorKey', () => import('../modules/sources/connectors/ConnectorCatalogPage'), 'ConnectorCatalogPage'),
    lazyPage('sources/assets', () => import('../modules/sources/assets/AssetsPage'), 'AssetsPage'),
    lazyPage('sources/assets/:assetId', () => import('../modules/sources/assets/AssetsPage'), 'AssetsPage'),
    lazyPage('sources/runs', () => import('../modules/sources/validation-runs/RunsPage'), 'RunsPage'),
    lazyPage('sources/runs/:runId', () => import('../modules/sources/validation-runs/RunsPage'), 'RunsPage'),
    lazyPage('sources/approvals', () => import('../modules/sources/approvals/ApprovalsPage'), 'ApprovalsPage'),
    lazyPage('sources/approvals/:candidateId', () => import('../modules/sources/approvals/ApprovalsPage'), 'ApprovalsPage'),
    lazyPage('sources/:sourceId', () => import('../modules/sources/detail/SourceDetailPage'), 'SourceDetailPage'),

    // L5-M03 — pipeline operations
    lazyPage('pipeline', () => import('../modules/processing/overview/PipelinePage'), 'PipelinePage'),
    lazyPage('pipeline/runs', () => import('../modules/processing/runs/ProcessingRunsPage'), 'ProcessingRunsPage'),
    lazyPage('pipeline/runs/:runId', () => import('../modules/processing/run-detail/RunDetailPage'), 'RunDetailPage'),
    lazyPage('pipeline/stages', () => import('../modules/processing/stages/StagesPage'), 'StagesPage'),
    // The former M04 JSON editor and per-record output page are gone; M04 policies are read-only in
    // Policy Center and the normalization summary lives in the Run detail "Output" tab.
    redirect('pipeline/normalization', '/governance/policies?policy=m04'),
    redirect('pipeline/m04-outputs', '/pipeline/runs'),

    // L5-M03 — processing outputs
    lazyPage('outputs/entities', () => import('../modules/outputs/entities/EntitiesPage'), 'EntitiesPage'),
    lazyPage('outputs/entities/:entityId', () => import('../modules/outputs/profile/ProfilePage'), 'ProfilePage'),
    lazyPage('outputs/documents/:assetId', () => import('../modules/outputs/profile/ProfilePage'), 'ProfilePage'),
    lazyPage('outputs/semantics', () => import('../modules/outputs/semantics/SemanticsPage'), 'SemanticsPage'),
    lazyPage('outputs/chunks', () => import('../modules/outputs/chunks/ChunksPage'), 'ChunksPage'),

    // L5-M05 — quality & review
    lazyPage('quality', () => import('../modules/quality/dashboard/QualityPage'), 'QualityPage'),
    lazyPage('quality/reports/:reportId', () => import('../modules/quality/report/QualityReportPage'), 'QualityReportPage'),
    lazyPage('quality/review', () => import('../modules/quality/review/ReviewPage'), 'ReviewPage'),

    // L5-M04 — catalog & retrieval
    lazyPage('catalog', () => import('../modules/catalog/overview/CatalogPage'), 'CatalogPage'),
    lazyPage('catalog/manifests/:manifestId', () => import('../modules/catalog/manifest/ManifestPage'), 'ManifestPage'),
    lazyPage('catalog/lineage', () => import('../modules/catalog/lineage/LineagePage'), 'LineagePage'),
    lazyPage('catalog/storage', () => import('../modules/catalog/storage/StoragePage'), 'StoragePage'),
    lazyPage('catalog/query', () => import('../modules/catalog/query/QueryPage'), 'QueryPage'),

    // Monitoring & governance
    lazyPage('monitoring/health', () => import('../modules/monitoring/health/HealthPage'), 'HealthPage'),
    lazyPage('monitoring/alerts', () => import('../modules/monitoring/alerts/AlertsPage'), 'AlertsPage'),
    lazyPage('governance/policies', () => import('../modules/administration/policies/PoliciesPage'), 'PoliciesPage'),
    lazyPage('audit', () => import('../modules/administration/audit/AuditPage'), 'AuditPage'),
    lazyPage('administration/access-control', () => import('../modules/administration/access-control/AccessControlPage'), 'AccessControlPage'),

    // Legacy routes → new routes, kept for one release.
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
    redirect('layer2/normalization', '/governance/policies?policy=m04'),
    redirect('layer2/m04-outputs', '/pipeline/runs'),
    redirect('layer2/semantics', '/outputs/semantics'),
    redirect('layer2/chunks', '/outputs/chunks'),
    redirect('layer2/reviews', '/quality/review'),
    redirect('layer2/reviews/:taskId', '/quality/review'),
    redirect('layer2/publication', '/catalog'),
    {path: '*', element: <NotFound />},
  ]},
  ]},
];

export const router = createBrowserRouter(routes);
