import {matchPath} from 'react-router-dom';
import type {IconName} from '../../shared/ui/Icon';

export type BadgeKey = 'publish' | 'runs' | 'review' | 'alerts';

export interface NavItem {
  key: string;
  label: string;
  icon: IconName;
  path: string;
  /** Screen code of the spec (README §2). */
  screen: string;
  badge?: BadgeKey;
}

export interface NavGroup {
  title: string;
  code: string;
  items: NavItem[];
}

/** Sidebar groups (README §2 / G-01). Paths are the new routes of the Control Plane. */
export const NAV_GROUPS: NavGroup[] = [
  {title: 'Tổng quan', code: '', items: [
    {key: 'overview', label: 'Tổng quan hệ thống', icon: 'dash', path: '/', screen: 'G-02'},
  ]},
  {title: 'Nguồn & Connector', code: 'L5-M02', items: [
    {key: 'sources', label: 'Nguồn dữ liệu', icon: 'db', path: '/sources', screen: 'M02-02'},
    {key: 'connectors', label: 'Connector', icon: 'plug', path: '/sources/connectors', screen: 'M02-01'},
    {key: 'assets', label: 'Asset', icon: 'pkg', path: '/sources/assets', screen: 'M02-06'},
    {key: 'publish', label: 'Duyệt & Publish', icon: 'ok', path: '/sources/approvals', screen: 'M02-07', badge: 'publish'},
    {key: 'validation', label: 'Validation & Discovery', icon: 'scan', path: '/sources/runs', screen: 'M02-05'},
  ]},
  {title: 'Pipeline', code: 'L5-M03', items: [
    {key: 'pipeline', label: 'Tổng quan pipeline', icon: 'workflow', path: '/pipeline', screen: 'M03-01'},
    {key: 'runs', label: 'Processing Runs', icon: 'playc', path: '/pipeline/runs', screen: 'M03-02', badge: 'runs'},
    {key: 'stages', label: 'Điều phối giai đoạn', icon: 'branch', path: '/pipeline/stages', screen: 'M03-04'},
  ]},
  {title: 'Kết quả xử lý', code: '', items: [
    {key: 'entities', label: 'Thực thể (M05)', icon: 'network', path: '/outputs/entities', screen: 'M03-07'},
    {key: 'semantic', label: 'Ngữ nghĩa (M06)', icon: 'sparkles', path: '/outputs/semantics', screen: 'M03-09'},
    {key: 'chunks', label: 'Chunks & Tìm kiếm (M07)', icon: 'search', path: '/outputs/chunks', screen: 'M03-10'},
  ]},
  {title: 'Chất lượng & Review', code: 'L5-M05', items: [
    {key: 'quality', label: 'Quality Dashboard', icon: 'gauge', path: '/quality', screen: 'M05-01'},
    {key: 'review', label: 'Review Workspace', icon: 'clip', path: '/quality/review', screen: 'M05-03', badge: 'review'},
  ]},
  {title: 'Catalog & Truy xuất', code: 'L5-M04', items: [
    {key: 'catalog', label: 'Data Catalog', icon: 'book', path: '/catalog', screen: 'M04-01'},
    {key: 'lineage', label: 'Lineage', icon: 'merge', path: '/catalog/lineage', screen: 'M04-03'},
    {key: 'sync', label: 'Đồng bộ Layer 3', icon: 'refresh', path: '/catalog/storage', screen: 'M04-04'},
    {key: 'query', label: 'Knowledge Query', icon: 'chat', path: '/catalog/query', screen: 'M04-05'},
  ]},
  {title: 'Giám sát', code: '', items: [
    {key: 'health', label: 'Sức khỏe hệ thống', icon: 'pulse', path: '/monitoring/health', screen: 'M03-05'},
    {key: 'alerts', label: 'Cảnh báo & Lỗi', icon: 'tri', path: '/monitoring/alerts', screen: 'M03-06', badge: 'alerts'},
  ]},
  {title: 'Quản trị', code: '', items: [
    {key: 'policy', label: 'Policy Center (L5-M06)', icon: 'shield', path: '/governance/policies', screen: 'M06-01'},
    {key: 'audit', label: 'Audit & Activity (L5-M07)', icon: 'history', path: '/audit', screen: 'M07-01'},
    {key: 'settings', label: 'Thiết lập', icon: 'sliders', path: '/settings', screen: 'G-03'},
  ]},
];

export const NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap(group => group.items);

/** Detail routes (not in the sidebar) and the sidebar item they belong to. */
const DETAIL_ROUTES: {pattern: string; parent: string; label: string; idParam?: string}[] = [
  {pattern: '/sources/new', parent: 'sources', label: 'Tạo nguồn'},
  {pattern: '/sources/:sourceId', parent: 'sources', label: 'Chi tiết nguồn', idParam: 'sourceId'},
  {pattern: '/sources/assets/:assetId', parent: 'assets', label: 'Chi tiết asset', idParam: 'assetId'},
  {pattern: '/sources/runs/:runId', parent: 'validation', label: 'Chi tiết run', idParam: 'runId'},
  {pattern: '/sources/approvals/:candidateId', parent: 'publish', label: 'Candidate', idParam: 'candidateId'},
  {pattern: '/pipeline/runs/:runId', parent: 'runs', label: 'Chi tiết run', idParam: 'runId'},
  {pattern: '/outputs/entities/:entityId', parent: 'entities', label: 'Hồ sơ 360', idParam: 'entityId'},
  {pattern: '/outputs/documents/:assetId', parent: 'entities', label: 'Hồ sơ tài liệu', idParam: 'assetId'},
  {pattern: '/quality/reports/:reportId', parent: 'quality', label: 'Báo cáo', idParam: 'reportId'},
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
    return {item: exact, crumbs: [...(group && group.title !== 'Tổng quan' ? [{label: group.title}] : []), {label: exact.label}]};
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
        ...(group && group.title !== 'Tổng quan' ? [{label: group.title}] : []),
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
    crumbs: item ? [...(group && group.title !== 'Tổng quan' ? [{label: group.title}] : []), {label: item.label}] : [],
  };
}
