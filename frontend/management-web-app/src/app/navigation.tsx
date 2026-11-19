import {
  AppstoreOutlined, AuditOutlined, CheckSquareOutlined, CloudServerOutlined,
  ApartmentOutlined, ClusterOutlined, DashboardOutlined, DatabaseOutlined,
  SafetyCertificateOutlined, SettingOutlined, ThunderboltOutlined,
  ExperimentOutlined, FileSearchOutlined, BlockOutlined,
} from '@ant-design/icons';
import type {ReactNode} from 'react';

export type NavigationItem = {
  key: string;
  label: string;
  icon: ReactNode;
  path?: string;
  disabledReason?: string;
};

export const navigationItems: NavigationItem[] = [
  {key: 'layer2-overview', label: 'Layer 2 / Tổng quan', icon: <ApartmentOutlined />, path: '/layer2'},
  {key: 'layer2-runs', label: 'Layer 2 / Processing Runs', icon: <ThunderboltOutlined />, path: '/layer2/runs'},
  {key: 'layer2-entities', label: 'Layer 2 / Kết quả M05', icon: <ClusterOutlined />, path: '/layer2/entities'},
  {key: 'layer2-m06', label: 'Layer 2 / Kết quả M06', icon: <ExperimentOutlined />, path: '/layer2/m06'},
  {key: 'layer2-m07', label: 'Layer 2 / Kết quả M07', icon: <BlockOutlined />, path: '/layer2/m07'},
  {key: 'layer2-m08', label: 'Layer 2 / Kết quả M08', icon: <SafetyCertificateOutlined />, path: '/layer2/m08'},
  {key: 'layer2-normalization', label: 'Layer 2 / Normalization', icon: <SettingOutlined />, path: '/layer2/normalization'},
  {key: 'layer2-m04-outputs', label: 'Layer 2 / Output M04', icon: <FileSearchOutlined />, path: '/layer2/m04-outputs'},
  {key: 'layer2-entity-resolution', label: 'Layer 2 / Entity Resolution', icon: <ClusterOutlined />, path: '/layer2/entity-resolution'},
  {key: 'layer2-platform-health', label: 'Layer 2 / Platform Health', icon: <SafetyCertificateOutlined />, path: '/layer2/platform-health'},
  {key: 'layer2-semantics', label: 'Layer 2 / Semantics', icon: <FileSearchOutlined />, path: '/layer2/semantics'},
  {key: 'layer2-chunks', label: 'Layer 2 / Chunks & Embeddings', icon: <ClusterOutlined />, path: '/layer2/chunks'},
  {key: 'layer2-reviews', label: 'Layer 2 / Review Queue', icon: <CheckSquareOutlined />, path: '/layer2/reviews'},
  {key: 'layer2-publication', label: 'Layer 2 / Publication', icon: <SafetyCertificateOutlined />, path: '/layer2/publication'},
  {key: 'dashboard', label: 'Tổng quan', icon: <DashboardOutlined />, path: '/dashboard'},
  {key: 'connectors', label: 'Connectors', icon: <AppstoreOutlined />, path: '/connectors'},
  {key: 'sources', label: 'Nguồn dữ liệu', icon: <DatabaseOutlined />, path: '/sources'},
  {key: 'assets', label: 'Tài sản dữ liệu', icon: <CloudServerOutlined />, path: '/assets'},
  {key: 'runs', label: 'Vận hành / Runs', icon: <ThunderboltOutlined />, path: '/operations/runs'},
  {key: 'approvals', label: 'Phê duyệt', icon: <CheckSquareOutlined />, path: '/approvals'},
  {key: 'audit', label: 'Nhật ký', icon: <AuditOutlined />, path: '/audit'},
  {key: 'settings', label: 'Thiết lập', icon: <SettingOutlined />, disabledReason: 'Chưa khả dụng'},
];

export function selectedNavigationKey(pathname: string): string | undefined {
  return navigationItems
    .filter((item) => item.path && (pathname === item.path || pathname.startsWith(`${item.path}/`)))
    .sort((left, right) => (right.path?.length ?? 0) - (left.path?.length ?? 0))[0]?.key;
}
