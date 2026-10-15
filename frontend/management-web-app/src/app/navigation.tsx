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
  {key: 'sources', label: 'Nguồn dữ liệu', icon: <DatabaseOutlined />, disabledReason: 'Chưa khả dụng'},
  {key: 'assets', label: 'Tài sản dữ liệu', icon: <CloudServerOutlined />, disabledReason: 'Chưa khả dụng'},
  {key: 'runs', label: 'Vận hành / Runs', icon: <ThunderboltOutlined />, disabledReason: 'Chưa khả dụng'},
  {key: 'approvals', label: 'Phê duyệt', icon: <CheckSquareOutlined />, disabledReason: 'Chưa khả dụng'},
  {key: 'audit', label: 'Nhật ký', icon: <AuditOutlined />, disabledReason: 'Chưa khả dụng'},
  {key: 'settings', label: 'Thiết lập', icon: <SettingOutlined />, disabledReason: 'Chưa khả dụng'},
];
