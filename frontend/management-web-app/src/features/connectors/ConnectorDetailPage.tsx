import {ArrowLeftOutlined, CheckOutlined, CloseOutlined, LinkOutlined, LockOutlined, PlusOutlined} from '@ant-design/icons';
import {useQuery} from '@tanstack/react-query';
import {Button, Card, Descriptions, Divider, Space, Tag, Typography} from 'antd';
import {Link, useParams} from 'react-router-dom';
import {getConnector} from '../../api/management';
import {ErrorState, LoadingState} from '../../components/AsyncState';
import {canCreateSource, labels} from '../management/model';
import {ConnectorLogo} from '../../shared/ui/connectors/ConnectorLogo';

const {Title, Paragraph, Text} = Typography;

export function ConnectorDetailPage() {
  const {connectorKey = ''} = useParams();
  const query = useQuery({queryKey: ['connector', connectorKey], queryFn: () => getConnector(connectorKey), enabled: Boolean(connectorKey)});
  if (query.isPending) return <><h1 className="dp-sr-only">Chi tiết connector</h1><LoadingState label="Đang tải chi tiết connector" /></>;
  if (query.isError) return <><h1 className="dp-sr-only">Chi tiết connector</h1><ErrorState error={query.error} retry={() => void query.refetch()} /></>;
  const connector = query.data;
  const creatable = canCreateSource(connector);
  return (
    <div className="page-stack">
      <Link to="/connectors"><ArrowLeftOutlined /> Trở lại danh mục</Link>
      <header className="page-heading connector-heading">
        <div className="connector-hero"><ConnectorLogo connectorKey={connector.key} connectorName={connector.name_en} large /><div><Space wrap><Tag color={connector.project_scope === 'THESIS_CORE' ? 'blue' : 'default'}>{labels.scope[connector.project_scope]}</Tag><Tag>{labels.status[connector.runtime_status]}</Tag></Space><Title level={1}>{connector.name_vi || connector.name_en}</Title><Paragraph>{connector.documentation_summary}</Paragraph></div></div>
        {creatable && <Link to={`/sources/new?connector=${encodeURIComponent(connector.key)}`}><Button type="primary" icon={<PlusOutlined />}>Tạo kết nối</Button></Link>}
      </header>
      {!creatable && <Card className="policy-card"><Space align="start"><LockOutlined /><div><Text strong>Chưa thể tạo kết nối</Text><Paragraph>{connector.disabled_reason || 'Backend chưa cấp quyền cho thao tác này.'}</Paragraph></div></Space></Card>}
      <Card title="Thông tin connector">
        <Descriptions column={{xs: 1, sm: 2}}>
          <Descriptions.Item label="Provider">{connector.provider}</Descriptions.Item>
          <Descriptions.Item label="Native category">{labels.category[connector.native_category]}</Descriptions.Item>
          <Descriptions.Item label="Project scope">{labels.scope[connector.project_scope]}</Descriptions.Item>
          <Descriptions.Item label="Runtime status">{labels.status[connector.runtime_status]}</Descriptions.Item>
          <Descriptions.Item label="Config schema version">{connector.config_schema_version || 'Chưa công bố'}</Descriptions.Item>
          <Descriptions.Item label="Adapter availability">{connector.adapter_available ? <Tag icon={<CheckOutlined />} color="success">Có</Tag> : <Tag icon={<CloseOutlined />}>Không</Tag>}</Descriptions.Item>
        </Descriptions>
        <Divider />
        <Title level={4}>Accepted data kinds</Title>
        <Space wrap>{connector.accepted_data_kinds.length ? connector.accepted_data_kinds.map((kind) => <Tag color="cyan" key={kind}>{labels.kind[kind]}</Tag>) : <Text type="secondary">Không có data kind được chấp nhận.</Text>}</Space>
        <Title level={4}>Native capabilities</Title>
        <Space wrap>{connector.native_capabilities.map((capability) => <Tag key={capability}>{capability}</Tag>)}</Space>
        <Title level={4}>Allowed actions</Title>
        <Space wrap>{connector.allowed_actions.map((action) => <Tag color="geekblue" key={action}>{action}</Tag>)}</Space>
        <Divider />
        <Space align="start"><LinkOutlined /><div><Text strong>Tài liệu và trợ giúp</Text><Paragraph>{connector.documentation_summary} Tài liệu cấu hình chi tiết sẽ được công bố cùng adapter khả dụng.</Paragraph></div></Space>
      </Card>
    </div>
  );
}
