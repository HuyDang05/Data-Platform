import {BellOutlined, MenuOutlined, SafetyCertificateOutlined} from '@ant-design/icons';
import {Avatar, Breadcrumb, Button, Drawer, Grid, Layout, Menu, Space, Tag, Tooltip} from 'antd';
import type {MenuProps} from 'antd';
import {useMemo, useState} from 'react';
import {Link, Outlet, useLocation, useNavigate} from 'react-router-dom';
import {navigationItems} from './navigation';

const {Header, Content, Sider} = Layout;

function Navigation({onNavigate}: {onNavigate?: () => void}) {
  const location = useLocation();
  const navigate = useNavigate();
  const items: MenuProps['items'] = navigationItems.map((item) => ({
    key: item.key,
    icon: item.icon,
    disabled: !item.path,
    label: item.path ? item.label : (
      <Tooltip title={item.disabledReason} placement="right">
        <span>{item.label}<small className="nav-soon">Sắp có</small></span>
      </Tooltip>
    ),
    onClick: item.path ? () => { navigate(item.path!); onNavigate?.(); } : undefined,
  }));
  const selected = navigationItems.find((item) => item.path && location.pathname.startsWith(item.path))?.key;
  return <Menu theme="dark" mode="inline" selectedKeys={selected ? [selected] : []} items={items} />;
}

export function AppShell() {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const screens = Grid.useBreakpoint();
  const location = useLocation();
  const crumbs = useMemo(() => {
    if (location.pathname.startsWith('/connectors/')) return [
      {title: <Link to="/connectors">Connectors</Link>}, {title: 'Chi tiết'},
    ];
    if (location.pathname === '/connectors') return [{title: 'Connectors'}];
    return [{title: 'Tổng quan'}];
  }, [location.pathname]);

  const brand = (
    <div className="brand">
      <span className="brand-mark"><SafetyCertificateOutlined /></span>
      <span><strong>Data Platform</strong><small>Management</small></span>
    </div>
  );

  return (
    <Layout className="app-layout">
      {screens.lg ? <Sider width={248} className="app-sider">{brand}<Navigation /></Sider> : (
        <Drawer title={brand} placement="left" width={280} open={drawerOpen} onClose={() => setDrawerOpen(false)} styles={{body: {padding: 0, background: '#08284a'}}}>
          <Navigation onNavigate={() => setDrawerOpen(false)} />
        </Drawer>
      )}
      <Layout>
        <Header className="topbar">
          <Space>
            {!screens.lg && <Button aria-label="Mở điều hướng" icon={<MenuOutlined />} onClick={() => setDrawerOpen(true)} />}
            <Breadcrumb items={crumbs} />
          </Space>
          <Space size="middle">
            <Tag color="success">Hệ thống trực tuyến</Tag>
            <Button type="text" aria-label="Thông báo" icon={<BellOutlined />} />
            <Avatar className="user-avatar">QT</Avatar>
            {screens.sm && <span className="user-copy"><strong>Quản trị viên</strong><small>Platform Operator</small></span>}
          </Space>
        </Header>
        <div className="notification-region" aria-live="polite" />
        <Content className="app-content"><Outlet /></Content>
      </Layout>
    </Layout>
  );
}
