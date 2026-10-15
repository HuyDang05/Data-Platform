import {ApiOutlined, CheckCircleOutlined, ClockCircleOutlined, DatabaseOutlined, FileSearchOutlined, SyncOutlined, TeamOutlined} from '@ant-design/icons';
import {Alert, Button, Card, Col, Empty, Row, Space, Statistic, Tag, Typography} from 'antd';
import {useQuery} from '@tanstack/react-query';
import {getDashboard} from '../../api/management';
import {ErrorState, LoadingState} from '../../components/AsyncState';

const {Title, Paragraph, Text} = Typography;

function SummaryCard({title, status, icon}: {title: string; status?: string; icon: React.ReactNode}) {
  const available = status === 'AVAILABLE';
  return (
    <Card className="summary-card">
      <Space orientation="vertical" size={12}>
        <span className="summary-icon">{icon}</span>
        <Text type="secondary">{title}</Text>
        <Tag color={available ? 'success' : 'default'}>{available ? 'Có dữ liệu' : 'Chưa khả dụng'}</Tag>
      </Space>
    </Card>
  );
}

export function DashboardPage() {
  const query = useQuery({queryKey: ['dashboard'], queryFn: getDashboard});
  if (query.isPending) return <LoadingState label="Đang tải tổng quan" />;
  if (query.isError) return <ErrorState error={query.error} retry={() => void query.refetch()} />;
  const data = query.data;
  return (
    <div className="page-stack">
      <header className="page-heading">
        <div><Text className="eyebrow">TRUNG TÂM VẬN HÀNH</Text><Title level={1}>Tổng quan nền tảng</Title><Paragraph>Nắm bắt sức khỏe và mức độ sẵn sàng, không trộn quy trình cấu hình nguồn vào dashboard.</Paragraph></div>
        <Button icon={<SyncOutlined spin={query.isFetching} />} onClick={() => void query.refetch()}>Làm mới</Button>
      </header>
      {query.isFetching && <Alert type="info" showIcon message="Dữ liệu đang được làm mới; thông tin bên dưới có thể đã cũ." />}
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} xl={6}><Card><Statistic title="Tổng connectors" value={data.connector_count} prefix={<ApiOutlined />} /></Card></Col>
        <Col xs={24} sm={12} xl={6}><Card><Statistic title="Connectors sẵn sàng" value={data.available_connector_count} prefix={<CheckCircleOutlined />} /></Card></Col>
        <Col xs={24} sm={12} xl={6}><SummaryCard title="Nguồn theo vòng đời" status={data.source_summary.status} icon={<DatabaseOutlined />} /></Col>
        <Col xs={24} sm={12} xl={6}><SummaryCard title="Runs gần đây" status={data.run_summary.status} icon={<ClockCircleOutlined />} /></Col>
        <Col xs={24} sm={12} xl={6}><SummaryCard title="Asset eligibility" status={data.asset_summary?.status} icon={<FileSearchOutlined />} /></Col>
        <Col xs={24} sm={12} xl={6}><SummaryCard title="Chờ phê duyệt" status={data.approval_summary?.status} icon={<TeamOutlined />} /></Col>
        <Col xs={24} sm={12} xl={6}><SummaryCard title="Sức khỏe nền tảng" status={data.platform_health?.status} icon={<CheckCircleOutlined />} /></Col>
      </Row>
      <Card title="Hoạt động gần đây" extra={<Tag>Read-only</Tag>}>
        {data.recent_activity?.length ? data.recent_activity.map((entry, index) => <pre key={index}>{JSON.stringify(entry)}</pre>) : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Gateway chưa cung cấp hoạt động gần đây." />}
      </Card>
    </div>
  );
}
