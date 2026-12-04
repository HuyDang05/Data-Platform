import {matchPath} from 'react-router-dom';
import type {IconName} from '../../shared/ui/Icon';

export type BadgeKey = 'publish' | 'runs' | 'review' | 'alerts';

export interface NavItem {
  key: string;
  label: string;
  icon: IconName;
  path: string;
  badge?: BadgeKey;
  /** Shown only to the platform administrator (signed-in accounts mode). */
  adminOnly?: boolean;
}

export interface NavGroup {
  title: string;
  items: NavItem[];
}

/** Sidebar groups. Paths are the new routes of the Control Plane. */
export const NAV_GROUPS: NavGroup[] = [
  {title: 'Overview', items: [
    {key: 'overview', label: 'Overview', icon: 'dash', path: '/'},
  ]},
  {title: 'Sources', items: [
    {key: 'sources', label: 'Sources', icon: 'db', path: '/sources'},
    {key: 'connectors', label: 'Connectors', icon: 'plug', path: '/sources/connectors'},
    {key: 'assets', label: 'Asset Explorer', icon: 'pkg', path: '/sources/assets'},
    {key: 'publish', label: 'Approvals & Publishing', icon: 'ok', path: '/sources/approvals', badge: 'publish'},
    {key: 'validation', label: 'Validation & Discovery', icon: 'scan', path: '/sources/runs'},
  ]},
  {title: 'Processing', items: [
    {key: 'pipeline', label: 'Processing Overview', icon: 'workflow', path: '/pipeline'},
    {key: 'runs', label: 'Processing Runs', icon: 'playc', path: '/pipeline/runs', badge: 'runs'},
    {key: 'stages', label: 'Stage Orchestration', icon: 'branch', path: '/pipeline/stages'},
  ]},
  {title: 'Outputs', items: [
    {key: 'entities', label: 'Entities', icon: 'network', path: '/outputs/entities'},
    {key: 'semantic', label: 'Semantics', icon: 'sparkles', path: '/outputs/semantics'},
    {key: 'chunks', label: 'Chunks & Search', icon: 'search', path: '/outputs/chunks'},
  ]},
  {title: 'Quality', items: [
    {key: 'quality', label: 'Quality Dashboard', icon: 'gauge', path: '/quality'},
    {key: 'review', label: 'Review Workspace', icon: 'clip', path: '/quality/review', badge: 'review'},
  ]},
  {title: 'Catalog & Query', items: [
    {key: 'catalog', label: 'Data Catalog', icon: 'book', path: '/catalog'},
    {key: 'lineage', label: 'Lineage', icon: 'merge', path: '/catalog/lineage'},
    {key: 'sync', label: 'Knowledge Store Sync', icon: 'refresh', path: '/catalog/storage'},
    {key: 'query', label: 'Knowledge Query', icon: 'chat', path: '/catalog/query'},
  ]},
  {title: 'Monitoring', items: [
    {key: 'health', label: 'System Health', icon: 'pulse', path: '/monitoring/health'},
    {key: 'alerts', label: 'Alerts & Errors', icon: 'tri', path: '/monitoring/alerts', badge: 'alerts'},
  ]},
  {title: 'Administration', items: [
    {key: 'policy', label: 'Policies', icon: 'shield', path: '/governance/policies'},
    {key: 'audit', label: 'Audit Log', icon: 'history', path: '/audit'},
    {key: 'access', label: 'Access Control', icon: 'user', path: '/administration/access-control', adminOnly: true},
    {key: 'settings', label: 'Settings', icon: 'sliders', path: '/settings'},
  ]},
];

export const NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap(group => group.items);

/** Detail routes (not in the sidebar) and the sidebar item they belong to. */
const DETAIL_ROUTES: {pattern: string; parent: string; label: string; idParam?: string}[] = [
  {pattern: '/sources/new', parent: 'sources', label: 'Create source'},
  {pattern: '/sources/:sourceId', parent: 'sources', label: 'Source details', idParam: 'sourceId'},
  {pattern: '/sources/assets/:assetId', parent: 'assets', label: 'Asset details', idParam: 'assetId'},
  {pattern: '/sources/runs/:runId', parent: 'validation', label: 'Run details', idParam: 'runId'},
  {pattern: '/sources/approvals/:candidateId', parent: 'publish', label: 'Publish candidate', idParam: 'candidateId'},
  {pattern: '/pipeline/runs/:runId', parent: 'runs', label: 'Processing run details', idParam: 'runId'},
  {pattern: '/outputs/entities/:entityId', parent: 'entities', label: '360° Profile', idParam: 'entityId'},
  {pattern: '/outputs/documents/:assetId', parent: 'entities', label: 'Document profile', idParam: 'assetId'},
  {pattern: '/quality/reports/:reportId', parent: 'quality', label: 'Report', idParam: 'reportId'},
  {pattern: '/catalog/manifests/:manifestId', parent: 'catalog', label: 'Manifest', idParam: 'manifestId'},
];

const BY_KEY = new Map(NAV_ITEMS.map(item => [item.key, item]));

export function groupOf(item: NavItem): NavGroup | undefined {
  return NAV_GROUPS.find(group => group.items.includes(item));
}

/** Short form of a long id for breadcrumbs: 3f2a9c1e…8b90. */
export function shortId(value: string): string {
  return value.length > 16 ? `${value.slice(0, 8)}…${value.slice(-4)}` : value;
}

export interface RouteContext {
  item: NavItem | undefined;
  crumbs: {label: string; path?: string; mono?: boolean}[];
}

export function routeContext(pathname: string): RouteContext {
  const normalized = pathname.length > 1 ? pathname.replace(/\/+$/, '') : pathname;
  const exact = NAV_ITEMS.find(candidate => candidate.path === normalized);
  if (exact) {
    const group = groupOf(exact);
    return {item: exact, crumbs: [...(group && group.title !== 'Overview' && group.title !== exact.label ? [{label: group.title}] : []), {label: exact.label}]};
  }
  for (const detail of DETAIL_ROUTES) {
    const match = matchPath(detail.pattern, pathname);
    if (!match) continue;
    const item = BY_KEY.get(detail.parent);
    const id = detail.idParam ? match.params[detail.idParam] : undefined;
    const group = item ? groupOf(item) : undefined;
    return {
      item,
      crumbs: [
        ...(group && group.title !== 'Overview' && group.title !== item?.label ? [{label: group.title}] : []),
        ...(item ? [{label: item.label, path: item.path}] : []),
        id ? {label: shortId(id), mono: true} : {label: detail.label},
      ],
    };
  }
  const item = [...NAV_ITEMS]
    .sort((left, right) => right.path.length - left.path.length)
    .find(candidate => candidate.path === '/' ? pathname === '/' : pathname === candidate.path || pathname.startsWith(`${candidate.path}/`));
  const group = item ? groupOf(item) : undefined;
  return {
    item,
    crumbs: item ? [...(group && group.title !== 'Overview' ? [{label: group.title}] : []), {label: item.label}] : [],
  };
}
