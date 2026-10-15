import {Button, Result} from 'antd';
import {createBrowserRouter, Link, Navigate} from 'react-router-dom';
import {AppShell} from './AppShell';
import {DashboardPage} from '../features/dashboard/DashboardPage';
import {ConnectorCatalogPage} from '../features/connectors/ConnectorCatalogPage';
import {ConnectorDetailPage} from '../features/connectors/ConnectorDetailPage';

function NotFound() {
  return <Result status="404" title="Không tìm thấy trang" subTitle="Địa chỉ này chưa tồn tại trong Management Web App." extra={<Link to="/dashboard"><Button type="primary">Về tổng quan</Button></Link>} />;
}

export const router = createBrowserRouter([
  {path: '/', element: <AppShell />, children: [
    {index: true, element: <Navigate to="/dashboard" replace />},
    {path: 'dashboard', element: <DashboardPage />},
    {path: 'connectors', element: <ConnectorCatalogPage />},
    {path: 'connectors/:connectorKey', element: <ConnectorDetailPage />},
    {path: '*', element: <NotFound />},
  ]},
]);
