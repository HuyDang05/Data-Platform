import {ArrowRightOutlined, FilePdfOutlined, DatabaseOutlined, SafetyOutlined, ApiOutlined, TeamOutlined, AuditOutlined} from '@ant-design/icons';
import {useQuery} from '@tanstack/react-query';
import {Card, Col, Empty, Input, Pagination, Row, Segmented, Select, Space, Table, Tabs, Tag, Typography} from 'antd';
import type {ColumnsType} from 'antd/es/table';
import {useState, type ReactNode} from 'react';
import {Link, useSearchParams} from 'react-router-dom';
import {getEntityExplorerEntities, getEntityExplorerReviews, getEntityExplorerSummary, type EntityCard, type ExplorerSummary, type ReviewStatus} from '../../../api/management';
import {outOfScopeLabels} from '../EntityResolutionProgress';
import {BuildingNotice, EntityLink, EntityTypeTag, ReviewPair, fmt} from './components';
import {entityTypeMeta, relationLabel, relationTypeLabel} from './labels';

const ENTITY_ORDER = ['CUSTOMER', 'ORDER', 'TICKET_COMPLAINT', 'DOCUMENT_MENTION'];
const sum = (values: Record<string, number> | undefined) => Object.values(values ?? {}).reduce((total, value) => total + value, 0);

function FlowColumn({icon, title, children}: {icon: ReactNode; title: string; children: ReactNode}) {
  return <div className="m05-flow-column">
    <Space className="m05-flow-title">{icon}<Typography.Text strong>{title}</Typography.Text></Space>
    {children}
  </div>;
}

function FlowLine({label, value, accent}: {label: string; value: number | undefined; accent?: string}) {
  return <div className="m05-flow-line"><span style={accent ? {borderLeftColor: accent} : undefined}>{label}</span><strong>{fmt(value)}</strong></div>;
}

function PipelineFlow({summary}: {summary: ExplorerSummary}) {
  const outOfScope = sum(summary.out_of_scope);
  return <Card className="m05-hero" title="Từ dữ liệu rời rạc đến thực thể hợp nhất">
    <div className="m05-flow">
      <FlowColumn icon={<DatabaseOutlined />} title="1 · Dữ liệu đầu vào (sau M04)">
        {(summary.sources ?? []).map(source => <FlowLine key={source.source_display_name} label={`${source.source_display_name} · ${source.assets} ${source.data_kind === 'FILE_BYTES' ? 'tài liệu' : 'collection'}`} value={source.records} />)}
      </FlowColumn>
      <ArrowRightOutlined className="m05-flow-arrow" />
      <FlowColumn icon={<TeamOutlined />} title="2 · Hồ sơ đưa vào ghép">
        {ENTITY_ORDER.map(type => <FlowLine key={type} label={`Hồ sơ ${entityTypeMeta[type]!.plural}`} value={summary.members_by_type?.[type]} accent={entityTypeMeta[type]!.accent} />)}
        <Typography.Text type="secondary" className="m05-flow-note">{fmt(outOfScope)} bản ghi giao dịch/danh mục nằm ngoài phạm vi ER (nối bằng mã ở bước sau)</Typography.Text>
      </FlowColumn>
      <ArrowRightOutlined className="m05-flow-arrow" />
      <FlowColumn icon={<SafetyOutlined />} title="3 · Thực thể hợp nhất">
        {ENTITY_ORDER.map(type => <FlowLine key={type} label={entityTypeMeta[type]!.label} value={summary.entities_by_type?.[type]} accent={entityTypeMeta[type]!.accent} />)}
      </FlowColumn>
      <ArrowRightOutlined className="m05-flow-arrow" />
      <FlowColumn icon={<ApiOutlined />} title="4 · Quan hệ giữa thực thể">
        {Object.entries(summary.relations_by_type ?? {}).map(([type, count]) => <FlowLine key={type} label={relationTypeLabel[type] ?? type} value={count} />)}
      </FlowColumn>
    </div>
  </Card>;
}

function Insight({title, value, detail, tone}: {title: string; value: ReactNode; detail: ReactNode; tone: string}) {
  return <Card className={`m05-insight m05-insight-${tone}`}>
    <Typography.Text type="secondary">{title}</Typography.Text>
    <div className="m05-insight-value">{value}</div>
    <Typography.Text>{detail}</Typography.Text>
  </Card>;
}

function Insights({summary}: {summary: ExplorerSummary}) {
  const customers = summary.members_by_type?.CUSTOMER ?? 0;
  const customerEntities = summary.entities_by_type?.CUSTOMER ?? 0;
  const sizes = summary.size_distribution?.CUSTOMER ?? {};
  const merged = Object.entries(sizes).filter(([size]) => Number(size) > 1);
  return <Row gutter={[16, 16]}>
    <Col xs={24} md={12} xl={6}><Insight tone="blue" title="Gộp hồ sơ trùng" value={<>{fmt(customers)} <ArrowRightOutlined /> {fmt(customerEntities)}</>} detail={<>hồ sơ khách hàng thành khách hàng duy nhất · {merged.map(([size, count]) => `${fmt(count)} người có ${size} hồ sơ`).join(', ')}</>} /></Col>
    <Col xs={24} md={12} xl={6}><Insight tone="purple" title="Nối PDF với dữ liệu MongoDB" value={fmt(summary.cross_source?.entities_mentioned_in_documents)} detail={<>khách hàng trong MongoDB được nhắc đích danh trong {fmt(summary.cross_source?.documents_linked_to_records)} tài liệu PDF</>} /></Col>
    <Col xs={24} md={12} xl={6}><Insight tone="red" title="Chặn gộp nhầm" value={fmt(summary.decisions_by_zone?.NO_LINK)} detail="cặp hồ sơ trùng tên hoặc trùng SĐT nhưng khác mã khách hàng nên được giữ tách riêng" /></Col>
    <Col xs={24} md={12} xl={6}><Insight tone="orange" title="Chờ người duyệt" value={fmt(summary.reviews_pending ?? summary.reviews)} detail={<>cặp đơn khách vãng lai ↔ khách hàng chỉ khớp qua SĐT hoặc email ({fmt(summary.review_requirements)} yêu cầu duyệt gốc · đã duyệt {fmt(summary.reviews_approved ?? 0)}, đã từ chối {fmt(summary.reviews_rejected ?? 0)})</>} /></Col>
  </Row>;
}

function Showcase({items}: {items: EntityCard[]}) {
  if (!items.length) return null;
  return <Card title="Xem thử một vài kết quả tiêu biểu" extra={<Typography.Text type="secondary">Bấm để mở hồ sơ hợp nhất</Typography.Text>}>
    <Row gutter={[12, 12]}>{items.map(item => <Col xs={24} md={12} xl={6} key={item.entity_id}>
      <Link to={`/layer2/entities/${encodeURIComponent(item.entity_id)}`} className="m05-showcase">
        <EntityTypeTag type={item.entity_type} />
        <Typography.Title level={5} style={{margin: '6px 0 0'}}>{item.title}</Typography.Title>
        <Typography.Text type="secondary">{item.subtitle}</Typography.Text>
        <div className="m05-showcase-meta">
          <span>{item.member_count} hồ sơ nguồn</span>
          {(item.relation_summary ?? []).map(relation => <span key={`${relation.type}-${relation.direction}`}>{relationLabel(relation.type, relation.direction)}: {relation.count}</span>)}
        </div>
      </Link>
    </Col>)}</Row>
  </Card>;
}

const facetOptions = [
  {value: '', label: 'Tất cả'},
  {value: 'merged', label: 'Gộp từ nhiều hồ sơ'},
  {value: 'in_documents', label: 'Được nhắc trong PDF'},
  {value: 'review', label: 'Có cặp cần duyệt'},
  {value: 'conflicts', label: 'Có hồ sơ bị chặn gộp nhầm'},
];

function EntityBrowser() {
  const [params, setParams] = useSearchParams();
  const entityType = params.get('type') ?? '';
  const facet = params.get('facet') ?? '';
  const q = params.get('q') ?? '';
  const page = Number(params.get('page') ?? '1');
  const pageSize = 20;
  const update = (changes: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value); else next.delete(key);
    }
    if (!('page' in changes)) next.delete('page');
    setParams(next, {replace: true});
  };
  const query = useQuery({
    queryKey: ['layer2', 'm05-explorer', 'entities', entityType, facet, q, page],
    queryFn: () => getEntityExplorerEntities({entityType: entityType || undefined, facet: facet || undefined, q: q || undefined, offset: (page - 1) * pageSize, limit: pageSize}),
  });
  const columns: ColumnsType<EntityCard> = [
    {title: 'Thực thể', render: (_, row) => <Space orientation="vertical" size={0}><Space wrap><EntityTypeTag type={row.entity_type} /><EntityLink card={row} /></Space>{row.subtitle && <Typography.Text type="secondary">{row.subtitle}</Typography.Text>}</Space>},
    {title: 'Ghép từ', width: 220, render: (_, row) => <Space orientation="vertical" size={0}><Typography.Text strong={row.member_count > 1}>{row.member_count} hồ sơ nguồn</Typography.Text><Typography.Text type="secondary">{row.assets.map(name => name.replace('quang_huy_commerce_2026.', '')).join(', ')}</Typography.Text></Space>},
    {title: 'Liên kết', render: (_, row) => <Space wrap size={4}>{(row.relation_summary ?? []).map(item => <Tag key={`${item.type}-${item.direction}`}>{item.type === 'MENTIONS' ? '📄 ' : ''}{relationLabel(item.type, item.direction)}: {fmt(item.count)}</Tag>)}{!(row.relation_summary ?? []).length && <Typography.Text type="secondary">—</Typography.Text>}</Space>},
    {title: '', width: 110, render: (_, row) => row.in_review ? <Tag color="orange">Cần duyệt</Tag> : null},
  ];
  return <Space orientation="vertical" style={{width: '100%'}}>
    <Space wrap>
      <Segmented value={entityType} onChange={value => update({type: String(value)})} options={[{value: '', label: 'Tất cả'}, ...ENTITY_ORDER.map(type => ({value: type, label: entityTypeMeta[type]!.label}))]} />
      <Select style={{minWidth: 230}} value={facet} onChange={value => update({facet: value})} options={facetOptions} aria-label="Lọc thực thể" />
      <Input.Search allowClear defaultValue={q} placeholder="Tìm tên, mã KH, mã đơn, email, SĐT…" style={{width: 320}} onSearch={value => update({q: value.trim()})} />
    </Space>
    <Table<EntityCard> rowKey="entity_id" size="middle" loading={query.isLoading} dataSource={query.data?.items ?? []} columns={columns} pagination={false} locale={{emptyText: <Empty description="Không có thực thể phù hợp" />}} />
    <Pagination current={page} pageSize={pageSize} total={query.data?.total ?? 0} showSizeChanger={false} showTotal={total => `${fmt(total)} thực thể`} onChange={value => update({page: String(value)})} />
  </Space>;
}

const reviewFilters: {value: ReviewStatus | ''; label: string}[] = [
  {value: 'PENDING', label: 'Chờ duyệt'},
  {value: 'APPROVED', label: 'Đã duyệt'},
  {value: 'REJECTED', label: 'Đã từ chối'},
  {value: '', label: 'Tất cả'},
];

function ReviewQueue() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<ReviewStatus | ''>('PENDING');
  const pageSize = 5;
  const query = useQuery({
    queryKey: ['layer2', 'm05-explorer', 'reviews', status, page],
    queryFn: () => getEntityExplorerReviews((page - 1) * pageSize, pageSize, status || undefined),
  });
  const counts = query.data?.counts ?? {};
  return <Space orientation="vertical" style={{width: '100%'}}>
    <Typography.Paragraph type="secondary">
      Những cặp dưới đây không được tự động liên kết vì chỉ trùng thông tin liên hệ (SĐT/email có thể dùng chung hoặc tái sử dụng). Người vận hành quyết định: <strong>Duyệt</strong> thì M05 tạo quan hệ; <strong>Từ chối</strong> thì hai bên được ghi nhận là không liên quan. Quyết định được lưu bền và các lần chạy M05 sau sẽ tôn trọng nó.
    </Typography.Paragraph>
    <Segmented
      value={status}
      onChange={value => { setStatus(value as ReviewStatus | ''); setPage(1); }}
      options={reviewFilters.map(item => ({value: item.value, label: item.value ? `${item.label} (${fmt(counts[item.value] ?? 0)})` : item.label}))}
    />
    {(query.data?.items ?? []).map(item => <ReviewPair key={item.review_requirement_id} review={item} />)}
    {query.data && !query.data.items.length && <Empty description={status === 'PENDING' ? 'Không còn cặp nào chờ duyệt' : 'Không có cặp nào'} />}
    <Pagination current={page} pageSize={pageSize} total={query.data?.total ?? 0} showSizeChanger={false} showTotal={total => `${fmt(total)} cặp`} onChange={setPage} />
  </Space>;
}

function OutOfScope({summary}: {summary: ExplorerSummary}) {
  const rows = Object.entries(summary.out_of_scope_by_asset ?? {}).flatMap(([asset, reasons]) => Object.entries(reasons).map(([reason, count]) => ({asset, reason, count})));
  return <Space orientation="vertical" style={{width: '100%'}}>
    <Typography.Paragraph type="secondary">
      Các collection này là dữ liệu giao dịch hoặc danh mục đã có sẵn mã chính xác (mã đơn, mã SKU…). Chúng không cần ghép thực thể mà sẽ được nối trực tiếp với đơn hàng hoặc sản phẩm ở các bước sau.
    </Typography.Paragraph>
    <Table rowKey={row => `${row.asset}-${row.reason}`} size="small" pagination={false} dataSource={rows} columns={[
      {title: 'Collection', dataIndex: 'asset', render: (value: string) => value.replace('quang_huy_commerce_2026.', '')},
      {title: 'Lý do', dataIndex: 'reason', render: (value: string) => outOfScopeLabels[value] ?? value},
      {title: 'Số bản ghi', dataIndex: 'count', align: 'right', render: (value: number) => fmt(value)},
    ]} />
  </Space>;
}

export function M05ResultsPage() {
  const query = useQuery({
    queryKey: ['layer2', 'm05-explorer', 'summary'],
    queryFn: getEntityExplorerSummary,
    refetchInterval: data => (data.state.data?.status.state === 'READY' ? 60_000 : 3_000),
  });
  const summary = query.data;
  const ready = summary?.status.state === 'READY';
  return <div className="page-stack layer2-page">
    <div className="page-heading"><div>
      <Typography.Text className="eyebrow">LAYER 2 · M05 · ENTITY RESOLUTION</Typography.Text>
      <Typography.Title level={1}>Kết quả hợp nhất thực thể</Typography.Title>
      <Typography.Paragraph>Hệ thống ghép hồ sơ từ MongoDB và tài liệu PDF thành khách hàng, đơn hàng, ticket duy nhất, kèm bằng chứng vì sao chúng được ghép và chúng liên quan với nhau thế nào.</Typography.Paragraph>
    </div>{summary?.status.built_at && <Typography.Text type="secondary">Cập nhật: {new Date(summary.status.built_at).toLocaleString('vi-VN')}</Typography.Text>}</div>
    {query.isError && <Card><Typography.Text type="danger">{(query.error as Error).message}</Typography.Text></Card>}
    {summary && !ready && <BuildingNotice status={summary.status} />}
    {summary && ready && <>
      <PipelineFlow summary={summary} />
      <Insights summary={summary} />
      <Showcase items={summary.showcase ?? []} />
      <Card>
        <Tabs items={[
          {key: 'entities', label: <Space><TeamOutlined />Thực thể ({fmt(sum(summary.entities_by_type))})</Space>, children: <EntityBrowser />},
          {key: 'reviews', label: <Space><AuditOutlined />Cần người duyệt ({fmt(summary.reviews_pending ?? summary.reviews)})</Space>, children: <ReviewQueue />},
          {key: 'out-of-scope', label: <Space><FilePdfOutlined />Ngoài phạm vi ER</Space>, children: <OutOfScope summary={summary} />},
        ]} />
      </Card>
    </>}
  </div>;
}
