import {
  ApiOutlined, CheckCircleOutlined, ClockCircleOutlined, DatabaseOutlined,
  FileSearchOutlined, SyncOutlined, TeamOutlined,
} from '@ant-design/icons';
import {Alert, Button, Card, Col, Empty, Listy, Row, Space, Statistic, Tag, Typography} from 'antd';
import {useQuery} from '@tanstack/react-query';
import {getDashboard} from '../../api/management';
import {ErrorState, LoadingState} from '../../components/AsyncState';

const {Title, Paragraph, Text} = Typography;
type Summary = {status: 'AVAILABLE' | 'UNAVAILABLE'} & Record<string, unknown>;

function numeric(summary: Summary | undefined, key: string) {
  const value = summary?.[key];
  return typeof value === 'number' ? value : undefined;
}

function mapEntries(summary: Summary | undefined, key: string) {
  const value = summary?.[key];
  if (!value || typeof value !== 'object' || Array.isArray(value)) return [];
  return Object.entries(value as Record<string, unknown>)
    .filter((entry): entry is [string, number | string] => ['number', 'string'].includes(typeof entry[1]));
}

function activityKey(entry: Record<string, unknown>) {
  const correlationId = entry.correlation_id;
  if (typeof correlationId === 'string' && correlationId) return correlationId;
  return [entry.timestamp, entry.action, entry.resource, entry.outcome].map(value => String(value ?? '')).join(':');
}

function SummaryCard({title, summary, icon, valueKey = 'total'}: {
  title: string;
  summary?: Summary;
  icon: React.ReactNode;
  valueKey?: string;
}) {
  if (!summary || summary.status === 'UNAVAILABLE') {
    return <Card className="summary-card"><Space orientation="vertical" size={12}>
      <span className="summary-icon">{icon}</span><Text type="secondary">{title}</Text>
      <Tag>UNAVAILABLE</Tag>
    </Space></Card>;
  }
  const value = numeric(summary, valueKey);
  return <Card className="summary-card">
    {value === undefined
      ? <Space orientation="vertical" size={12}><span className="summary-icon">{icon}</span><Text type="secondary">{title}</Text><Tag color="success">AVAILABLE</Tag></Space>
      : <Statistic title={title} value={value} prefix={icon} />}
  </Card>;
}

export function DashboardPage() {
  const query = useQuery({queryKey: ['dashboard'], queryFn: getDashboard});
  if (query.isPending) return <LoadingState label="Đang tải tổng quan" />;
  if (query.isError) return <ErrorState error={query.error} retry={() => void query.refetch()} />;
  const data = query.data;
  const source = data.source_summary as Summary;
  const runs = data.run_summary as Summary;
  const assets = data.asset_summary as Summary | undefined;
  const approvals = data.approval_summary as Summary | undefined;
  const health = data.platform_health as Summary | undefined;
  const healthLabel = typeof health?.health === 'string' ? health.health : 'UNAVAILABLE';
  return <div className="page-stack">
    <header className="page-heading">
      <div><Text className="eyebrow">TRUNG TÂM VẬN HÀNH</Text><Title level={1}>Tổng quan nền tảng</Title><Paragraph>Số liệu thật theo tổ chức; capability chưa có được hiển thị là UNAVAILABLE.</Paragraph></div>
      <Button icon={<SyncOutlined spin={query.isFetching} />} onClick={() => void query.refetch()}>Làm mới</Button>
    </header>
    {query.isFetching && <Alert type="info" showIcon title="Đang làm mới; dữ liệu đang hiển thị có thể đã cũ." />}
    <Row gutter={[16, 16]}>
      <Col xs={24} sm={12} xl={6}><Card><Statistic title="Tổng connectors" value={data.connector_count} prefix={<ApiOutlined />} /></Card></Col>
      <Col xs={24} sm={12} xl={6}><Card><Statistic title="Connectors AVAILABLE" value={data.available_connector_count} prefix={<CheckCircleOutlined />} /></Card></Col>
      <Col xs={24} sm={12} xl={6}><SummaryCard title="Nguồn dữ liệu" summary={source} icon={<DatabaseOutlined />} /></Col>
      <Col xs={24} sm={12} xl={6}><SummaryCard title="Validation / discovery runs" summary={runs} icon={<ClockCircleOutlined />} /></Col>
      <Col xs={24} sm={12} xl={6}><SummaryCard title="Assets" summary={assets} icon={<FileSearchOutlined />} /></Col>
      <Col xs={24} sm={12} xl={6}><SummaryCard title="Candidate chờ review" summary={approvals} valueKey="awaiting_review" icon={<TeamOutlined />} /></Col>
      <Col xs={24} sm={12} xl={6}><Card><Statistic title="Platform health" value={healthLabel} prefix={<CheckCircleOutlined />} /></Card></Col>
    </Row>
    <Row gutter={[16, 16]}>
      <Col xs={24} lg={8}><Card title="Source lifecycle">{source.status === 'AVAILABLE' ? <Space wrap>{mapEntries(source, 'by_lifecycle').map(([key, value]) => <Tag key={key}>{key}: {value}</Tag>)}</Space> : <Tag>UNAVAILABLE</Tag>}</Card></Col>
      <Col xs={24} lg={8}><Card title="Run states">{runs.status === 'AVAILABLE' ? <Space wrap>{mapEntries(runs, 'by_state').map(([key, value]) => <Tag key={key}>{key}: {value}</Tag>)}</Space> : <Tag>UNAVAILABLE</Tag>}</Card></Col>
      <Col xs={24} lg={8}><Card title="Asset eligibility">{assets?.status === 'AVAILABLE' ? <Space wrap>{mapEntries(assets, 'by_eligibility').map(([key, value]) => <Tag key={key}>{key}: {value}</Tag>)}</Space> : <Tag>UNAVAILABLE</Tag>}</Card></Col>
    </Row>
    <Card title="Hoạt động gần đây" extra={<Tag>Metadata only</Tag>}>
      {data.recent_activity?.length
        ? <Listy items={data.recent_activity} rowKey={activityKey} itemRender={(entry) => {
          const item = entry as Record<string, unknown>;
          return <Space orientation="vertical" size={2} style={{paddingBlock: 8}}>
            <Text strong>{`${String(item.action ?? 'UNKNOWN')} · ${String(item.outcome ?? '')}`}</Text>
            <Text type="secondary">{`${String(item.timestamp ?? '')} · ${String(item.resource ?? '')}`}</Text>
          </Space>;
        }} />
        : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Chưa có hoạt động gần đây." />}
    </Card>
  </div>;
}
