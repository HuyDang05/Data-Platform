import {ArrowLeftOutlined, CheckCircleTwoTone, StopOutlined} from '@ant-design/icons';
import {useQuery} from '@tanstack/react-query';
import {Alert, Button, Card, Col, Collapse, Empty, List, Row, Space, Table, Tag, Tooltip, Typography} from 'antd';
import {useMemo} from 'react';
import {Link, useNavigate, useParams} from 'react-router-dom';
import {getEntityExplorerEntity, type EntityCard, type EntityDetail, type LinkDecision} from '../../../api/management';
import {EntityLink, EntityTypeTag, Highlighted, MatchedChips, MemberCard, ReviewPair, fmt} from './components';
import {blockLabel, conflictLabel, entityTypeMeta, formatValue, reasonLabel, relationLabel, roleLabel, zoneMeta} from './labels';

const GRAPH_LIMIT = 14;

/** Radial picture: the entity in the middle, what it links to around it. */
function RelationGraph({entity}: {entity: EntityDetail}) {
  const navigate = useNavigate();
  const nodes = useMemo(() => entity.relations.flatMap(group => group.items.map(item => ({item, group}))).slice(0, GRAPH_LIMIT), [entity]);
  const total = entity.relations.reduce((count, group) => count + group.total, 0);
  if (!nodes.length) return <Empty description="Thực thể này chưa có quan hệ với thực thể khác" />;
  const width = 640;
  const height = 360;
  const cx = width / 2;
  const cy = height / 2;
  const radius = Math.min(cx, cy) - 54;
  const center = entityTypeMeta[entity.entity_type]?.accent ?? '#1677ff';
  return <div className="m05-graph">
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Sơ đồ quan hệ của thực thể">
      {nodes.map(({item, group}, index) => {
        const angle = (2 * Math.PI * index) / nodes.length - Math.PI / 2;
        const x = cx + radius * Math.cos(angle);
        const y = cy + radius * Math.sin(angle);
        const accent = entityTypeMeta[item.entity_type]?.accent ?? '#8c8c8c';
        return <g key={`${group.type}-${item.entity_id}`} className="m05-graph-node" onClick={() => navigate(`/layer2/entities/${encodeURIComponent(item.entity_id)}`)}>
          <line x1={cx} y1={cy} x2={x} y2={y} stroke={accent} strokeOpacity={0.45} strokeWidth={1.5} />
          <text x={(cx + x) / 2} y={(cy + y) / 2 - 4} className="m05-graph-edge" textAnchor="middle">{relationLabel(group.type, group.direction)}</text>
          <circle cx={x} cy={y} r={26} fill="var(--m05-node-bg)" stroke={accent} strokeWidth={2} />
          <text x={x} y={y + 4} textAnchor="middle" className="m05-graph-type" fill={accent}>{entityTypeMeta[item.entity_type]?.label.split(' ')[0]}</text>
          <text x={x} y={y + 42} textAnchor="middle" className="m05-graph-label">{item.title.length > 22 ? `${item.title.slice(0, 21)}…` : item.title}</text>
        </g>;
      })}
      <circle cx={cx} cy={cy} r={44} fill={center} />
      <text x={cx} y={cy - 4} textAnchor="middle" className="m05-graph-center">{entityTypeMeta[entity.entity_type]?.label}</text>
      <text x={cx} y={cy + 14} textAnchor="middle" className="m05-graph-center-sub">{entity.title.length > 16 ? `${entity.title.slice(0, 15)}…` : entity.title}</text>
    </svg>
    {total > nodes.length && <Typography.Text type="secondary">Đang hiển thị {nodes.length}/{fmt(total)} liên kết; danh sách đầy đủ ở phía dưới.</Typography.Text>}
  </div>;
}

function GoldenRecord({entity}: {entity: EntityDetail}) {
  const memberIndex = new Map(entity.members.map((member, index) => [member.member_id, index]));
  const rows = entity.golden.filter(item => item.role !== 'MENTION_KEY' && item.value);
  return <Card title={<Space><CheckCircleTwoTone twoToneColor="#52c41a" />Bản ghi hợp nhất (golden record)</Space>} extra={<Typography.Text type="secondary">Giá trị được chọn từ hồ sơ nguồn theo quy tắc survivorship</Typography.Text>}>
    <Table size="small" pagination={false} rowKey="role" dataSource={rows} columns={[
      {title: 'Thuộc tính', dataIndex: 'role', width: 170, render: (role: string) => roleLabel(role, entity.entity_type)},
      {title: 'Giá trị', dataIndex: 'value', render: (value: string) => <Typography.Text strong copyable={{text: value}}>{value}</Typography.Text>},
      {title: 'Lấy từ', width: 120, render: (_, row) => entity.members.length > 1 ? <Tag>Hồ sơ #{(memberIndex.get(row.selected_member) ?? 0) + 1}</Tag> : <Tag>Hồ sơ duy nhất</Tag>},
      {title: 'Mức nhất quán', width: 230, render: (_, row) => entity.members.length < 2
        ? <Typography.Text type="secondary">1 nguồn</Typography.Text>
        : row.distinct_values <= 1
          ? <Tag color="green">{row.contributors}/{entity.members.length} hồ sơ khớp nhau</Tag>
          : <Tooltip title="Các hồ sơ có giá trị khác nhau; hệ thống chọn theo độ tin cậy nguồn và tính hợp lệ"><Tag color="orange">{row.distinct_values} giá trị khác nhau</Tag></Tooltip>},
    ]} />
  </Card>;
}

function LinkReason({decision, entity}: {decision: LinkDecision; entity: EntityDetail}) {
  const index = new Map(entity.members.map((member, position) => [member.member_id, position + 1]));
  const [left, right] = decision.members ?? [];
  return <List.Item>
    <Space orientation="vertical" size={2}>
      <Space wrap>
        <Tag>Hồ sơ #{index.get(left ?? '')}</Tag><span>↔</span><Tag>Hồ sơ #{index.get(right ?? '')}</Tag>
        <Tag color={zoneMeta[decision.zone]?.color}>{zoneMeta[decision.zone]?.label ?? decision.zone}</Tag>
      </Space>
      <Typography.Text>{decision.reason_codes.map(reasonLabel).join(' · ')}</Typography.Text>
      <Space wrap size={4}>
        <Typography.Text type="secondary">Tìm thấy nhau nhờ {decision.blocks.map(code => blockLabel[code] ?? code).join(', ')} · giá trị trùng:</Typography.Text>
        <MatchedChips matched={decision.matched} />
      </Space>
    </Space>
  </List.Item>;
}

function RelatedSummary({card}: {card: EntityCard}) {
  const golden = new Map((card.golden ?? []).map(item => [item.role, item.value]));
  const parts: string[] = [];
  if (card.entity_type === 'ORDER') {
    const amount = golden.get('AMOUNT');
    if (amount) parts.push(`${Number(amount).toLocaleString('vi-VN')} ₫`);
    const created = golden.get('EVENT_TIME');
    if (created) parts.push(new Date(created).toLocaleDateString('vi-VN'));
  }
  if (card.entity_type === 'TICKET_COMPLAINT') {
    const created = golden.get('EVENT_TIME');
    if (created) parts.push(new Date(created).toLocaleDateString('vi-VN'));
    const orders = golden.get('ORDER_REFERENCE');
    if (orders) parts.push(`về đơn ${formatValue(safeJson(orders))}`);
  }
  if (card.entity_type === 'CUSTOMER' && card.subtitle) parts.push(card.subtitle);
  return parts.length ? <Typography.Text type="secondary">{parts.join(' · ')}</Typography.Text> : null;
}

function safeJson(value: string): unknown {
  try { return JSON.parse(value); } catch { return value; }
}

function Relations({entity}: {entity: EntityDetail}) {
  if (!entity.relations.length) return null;
  return <Card title="Liên kết với thực thể khác">
    <Row gutter={[16, 16]}>
      {entity.relations.map(group => <Col xs={24} lg={12} key={`${group.type}-${group.direction}`}>
        <Card size="small" type="inner" title={<Space>{relationLabel(group.type, group.direction)}<Tag>{fmt(group.total)}</Tag></Space>}>
          <List size="small" dataSource={group.items} renderItem={item => <List.Item>
            <Space orientation="vertical" size={2} style={{width: '100%'}}>
              <Space wrap><EntityTypeTag type={item.entity_type} /><EntityLink card={item} /><RelatedSummary card={item} /></Space>
              {(item.mentions ?? []).map((mention, position) => <div key={position} className="m05-mention">
                <Typography.Text type="secondary">📄 {mention.document_name}{mention.reading_order ? ` · dòng ${mention.reading_order}` : ''}</Typography.Text>
                {mention.text && <blockquote className="m05-quote"><Highlighted text={mention.text} needle={mention.value} /></blockquote>}
              </div>)}
            </Space>
          </List.Item>} />
        </Card>
      </Col>)}
    </Row>
  </Card>;
}

function NearMisses({entity}: {entity: EntityDetail}) {
  if (!entity.near_misses.length) return null;
  return <Card title={<Space><StopOutlined style={{color: '#cf1322'}} />Hồ sơ tương tự nhưng KHÔNG được gộp</Space>} extra={<Typography.Text type="secondary">{fmt(entity.near_miss_total)} cặp đã được kiểm tra</Typography.Text>}>
    <Typography.Paragraph type="secondary">Các hồ sơ này giống một phần (cùng tên, cùng SĐT…). Hệ thống đã so sánh rồi quyết định giữ tách riêng, để không gộp nhầm hai người khác nhau.</Typography.Paragraph>
    <List size="small" dataSource={entity.near_misses} renderItem={item => <List.Item>
      <Space orientation="vertical" size={2}>
        <Space wrap>
          {item.other_card && <><EntityTypeTag type={item.other_card.entity_type} /><EntityLink card={item.other_card} /><Typography.Text type="secondary">{item.other_card.subtitle}</Typography.Text></>}
          <Tag color={zoneMeta[item.zone]?.color}>{zoneMeta[item.zone]?.label ?? item.zone}</Tag>
        </Space>
        <Space wrap size={4}><Typography.Text type="secondary">Giống nhau:</Typography.Text><MatchedChips matched={item.matched} /></Space>
        {!!item.conflicts.length && <Space wrap size={4}><Typography.Text type="secondary">Khác nhau:</Typography.Text>{item.conflicts.map(conflict => <Tag key={conflict.code} color={conflict.severity === 'FATAL' ? 'red' : 'default'}>{conflictLabel(conflict.code)}</Tag>)}</Space>}
      </Space>
    </List.Item>} />
  </Card>;
}

export function M05EntityDetailPage() {
  const {entityId = ''} = useParams();
  const query = useQuery({queryKey: ['layer2', 'm05-explorer', 'entity', entityId], queryFn: () => getEntityExplorerEntity(entityId), retry: 1});
  const entity = query.data;
  const golden = useMemo(() => new Set((entity?.golden ?? []).map(item => item.value ?? '').filter(Boolean)), [entity]);
  return <div className="page-stack layer2-page">
    <Link to="/layer2/entities"><Button type="link" icon={<ArrowLeftOutlined />} style={{paddingLeft: 0}}>Kết quả hợp nhất thực thể</Button></Link>
    {query.isError && <Alert type="error" showIcon title="Không mở được thực thể" description={(query.error as Error).message} />}
    {query.isLoading && <Card loading />}
    {entity && <>
      <div className="page-heading"><div>
        <Space wrap><EntityTypeTag type={entity.entity_type} />{entity.in_review && <Tag color="orange">Có cặp chờ duyệt</Tag>}{entity.sources.map(source => <Tag key={source}>{source}</Tag>)}</Space>
        <Typography.Title level={1} style={{marginTop: 8}}>{entity.title}</Typography.Title>
        <Typography.Paragraph>
          {entity.subtitle && <><Typography.Text strong>{entity.subtitle}</Typography.Text> · </>}
          Hợp nhất từ <Typography.Text strong>{entity.member_count} hồ sơ nguồn</Typography.Text>
          {entity.relations.length ? <> · liên kết với <Typography.Text strong>{fmt(entity.relations.reduce((total, group) => total + group.total, 0))}</Typography.Text> thực thể khác</> : null}
        </Typography.Paragraph>
      </div></div>
      <Row gutter={[16, 16]}>
        <Col xs={24} xl={11}><Card title="Sơ đồ quan hệ" className="m05-graph-card"><RelationGraph entity={entity} /></Card></Col>
        <Col xs={24} xl={13}><GoldenRecord entity={entity} /></Col>
      </Row>
      <Card title={`Được hợp nhất từ ${entity.member_count} hồ sơ nguồn`} extra={<Typography.Text type="secondary"><mark className="m05-mark">Ô được tô sáng</mark> = giá trị trùng với bản ghi hợp nhất</Typography.Text>}>
        <div className="m05-members">{entity.members.map((member, index) => <MemberCard key={member.member_id} member={member} index={index} highlight={golden} />)}</div>
        {entity.linking.length > 0 && <Collapse style={{marginTop: 16}} defaultActiveKey={['why']} items={[{key: 'why', label: `Vì sao các hồ sơ này là một (${entity.linking.length} quyết định)`, children: <List size="small" dataSource={entity.linking} renderItem={item => <LinkReason decision={item} entity={entity} />} />}]} />}
      </Card>
      <Relations entity={entity} />
      {entity.reviews.length > 0 && <Card title="Cặp đang chờ người duyệt">{entity.reviews.map(review => <ReviewPair key={review.review_requirement_id} review={review} />)}</Card>}
      <NearMisses entity={entity} />
    </>}
  </div>;
}
