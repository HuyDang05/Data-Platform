import {ArrowRightOutlined, LockOutlined} from '@ant-design/icons';
import {Card, Space, Tag, Typography} from 'antd';
import {Link} from 'react-router-dom';
import {canCreateSource, labels, type ConnectorDefinition} from '../management/model';
import {ConnectorLogo} from './ConnectorLogo';

const {Paragraph, Text, Title} = Typography;

export function ConnectorCard({connector}: {connector: ConnectorDefinition}) {
  return (
    <Card className="connector-card" data-testid="connector-card">
      <div className="connector-card-top">
        <ConnectorLogo connectorKey={connector.key} connectorName={connector.name_en} />
        <Space wrap><Tag color={connector.project_scope === 'THESIS_CORE' ? 'blue' : 'default'}>{labels.scope[connector.project_scope]}</Tag><Tag>{labels.status[connector.runtime_status]}</Tag></Space>
      </div>
      <Title level={3}>{connector.name_vi || connector.name_en}</Title>
      <Text type="secondary">{connector.provider}</Text>
      <Paragraph ellipsis={{rows: 2}}>{connector.documentation_summary}</Paragraph>
      <Space wrap>{connector.accepted_data_kinds.length ? connector.accepted_data_kinds.map((kind) => <Tag color="cyan" key={kind}>{labels.kind[kind]}</Tag>) : <Tag>Không thuộc data kind khóa luận</Tag>}</Space>
      <div className="capability-line"><Text>{connector.native_capabilities.length} native capabilities</Text></div>
      {!canCreateSource(connector) && <div className="disabled-reason"><LockOutlined /><Text type="secondary">{connector.disabled_reason || 'Backend chưa cho phép tạo kết nối.'}</Text></div>}
      <Link className="card-detail-link" to={`/connectors/${connector.key}`}>Xem chi tiết <ArrowRightOutlined /></Link>
    </Card>
  );
}
