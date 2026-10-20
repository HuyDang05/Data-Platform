import {Button, Result} from 'antd';
import {createBrowserRouter, Link, Navigate} from 'react-router-dom';
import {AppShell} from './AppShell';
import {DashboardPage} from '../features/dashboard/DashboardPage';
import {ConnectorCatalogPage} from '../features/connectors/ConnectorCatalogPage';
import {ConnectorDetailPage} from '../features/connectors/ConnectorDetailPage';
import {SourceListPage} from '../features/sources/SourceListPage';
import {SourceCreatePage} from '../features/sources/SourceCreatePage';
import {SourceDetailPage} from '../features/sources/SourceDetailPage';

function NotFound() {
  return <Result status="404" title="Không tìm thấy trang" subTitle="Địa chỉ này chưa tồn tại trong Management Web App." extra={<Link to="/dashboard"><Button type="primary">Về tổng quan</Button></Link>} />;
}

function UnavailablePage({title}: {title: string}) {
  return <Result status="info" title={title} subTitle="Production gateway chưa compose projection này. Chức năng được giữ khóa để không hiển thị dữ liệu mẫu hoặc phát sinh lỗi máy chủ." extra={<Link to="/dashboard"><Button type="primary">Về tổng quan</Button></Link>} />;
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
    {path: 'assets/*', element: <UnavailablePage title="Tài sản dữ liệu chưa khả dụng" />},
    {path: 'operations/runs/*', element: <UnavailablePage title="Vận hành / Runs chưa khả dụng" />},
    {path: 'approvals/*', element: <UnavailablePage title="Phê duyệt chưa khả dụng" />},
    {path: 'audit', element: <UnavailablePage title="Nhật ký kiểm toán chưa khả dụng" />},
    {path: '*', element: <NotFound />},
  ]},
]);
