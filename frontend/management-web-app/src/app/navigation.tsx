import {
  AppstoreOutlined, AuditOutlined, CheckSquareOutlined, CloudServerOutlined,
  DashboardOutlined, DatabaseOutlined, SettingOutlined, ThunderboltOutlined,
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
  {key: 'dashboard', label: 'Tổng quan', icon: <DashboardOutlined />, path: '/dashboard'},
  {key: 'connectors', label: 'Connectors', icon: <AppstoreOutlined />, path: '/connectors'},
  {key: 'sources', label: 'Nguồn dữ liệu', icon: <DatabaseOutlined />, path: '/sources'},
  {key: 'assets', label: 'Tài sản dữ liệu', icon: <CloudServerOutlined />, disabledReason: 'Production M03 read projection chưa khả dụng'},
  {key: 'runs', label: 'Vận hành / Runs', icon: <ThunderboltOutlined />, disabledReason: 'Production M03 run projection chưa khả dụng'},
  {key: 'approvals', label: 'Phê duyệt', icon: <CheckSquareOutlined />, disabledReason: 'Production M03 candidate projection chưa khả dụng'},
  {key: 'audit', label: 'Nhật ký', icon: <AuditOutlined />, disabledReason: 'Production audit projection chưa khả dụng'},
  {key: 'settings', label: 'Thiết lập', icon: <SettingOutlined />, disabledReason: 'Chưa khả dụng'},
];
