import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Alert, App, Button, Card, Checkbox, Col, Input, Progress, Row, Table, Tabs, Tag, Typography} from 'antd';
import {useState} from 'react';
import {evaluateEntityResolutionPolicy, getEntityResolutionCollection, getEntityResolutionReadiness, promoteEntityResolutionSegment, startEntityResolution, type EntityResolutionReadinessItem} from '../../api/management';

const collections = ['policies', 'assignments', 'gold-fixtures', 'promotions', 'members', 'candidates', 'decisions', 'review_requirements', 'snapshots', 'relations', 'transitions', 'evaluations'] as const;

const identityFields = [
  'identity', 'policy_id', 'assignment_id', 'fixture_id', 'promotion_id', 'member_id',
  'candidate_id', 'decision_id', 'review_requirement_id', 'snapshot_id', 'relation_id',
  'transition_id', 'evaluation_id', 'checksum',
] as const;

function entityRowKey(collection: string, row: Record<string, unknown>) {
  for (const field of identityFields) {
    const value = row[field];
    if ((typeof value === 'string' && value) || typeof value === 'number') {
      return `${collection}:${field}:${String(value)}`;
    }
  }
  const canonicalEntries = Object.entries(row).sort(([left], [right]) => left.localeCompare(right));
  return `${collection}:${JSON.stringify(canonicalEntries)}`;
}

function CollectionTable({collection}: {collection: string}) {
  const query = useQuery({
    queryKey: ['layer2', 'entity-resolution', collection],
    queryFn: () => getEntityResolutionCollection(collection),
  });
  const rows = query.data?.items ?? [];
  const keys = Array.from(new Set(rows.flatMap(row => Object.keys(row)))).slice(0, 8);
  const columns = keys.map(key => ({
    title: key.replaceAll('_', ' '),
    dataIndex: key,
    render: (value: unknown) => typeof value === 'string'
      ? <Typography.Text code={key.endsWith('id') || key.includes('checksum')}>{value.length > 32 ? `${value.slice(0, 28)}…` : value}</Typography.Text>
      : <Typography.Text>{JSON.stringify(value)}</Typography.Text>,
  }));
  if (query.error) return <Alert type="error" showIcon title="Entity-resolution request failed" description={(query.error as Error).message} />;
  return <Table rowKey={row => entityRowKey(collection, row)} loading={query.isLoading} dataSource={rows} columns={columns} scroll={{x: 1000}} locale={{emptyText: 'No governed records yet'}} />;
}

function SummaryCard({collection}: {collection: string}) {
  const query = useQuery({
    queryKey: ['layer2', 'entity-resolution', collection],
    queryFn: () => getEntityResolutionCollection(collection),
  });
  return <Card><Typography.Text type="secondary">{collection.replaceAll('_', ' ')}</Typography.Text><Typography.Title level={2}>{query.data?.items.length ?? '—'}</Typography.Title></Card>;
}

const evaluationTemplate = JSON.stringify({policy_checksum: '', segment_id: '', calibration_fixture_checksum: '', held_out_fixture_checksum: '', calibration_cluster_ids: [], held_out_cluster_ids: [], positive_pairs: [], negative_pairs: [], predicted_links: [], candidates: []}, null, 2);
const promotionTemplate = JSON.stringify({promotion_id: '', segment_id: '', policy_checksum: '', evaluation_checksum: '', state: 'PROMOTED', promotion_checksum: ''}, null, 2);

const blockingLabels: Record<string, string> = {
  LEGACY_RUN_RESTART_REQUIRED: 'Run cũ cần chạy lại để dùng cơ chế M05 mới',
  NORMALIZATION_FAILED: 'M04 có dữ liệu lỗi hoặc bị cách ly',
  RUN_NOT_ACTIVE: 'Run không còn hoạt động',
  NORMALIZATION_INCOMPLETE: 'M04 chưa hoàn tất',
  ENTITY_RESOLUTION_STARTED: 'M05 đã được bắt đầu',
};

function EntityResolutionLauncher() {
  const {message} = App.useApp();
  const cache = useQueryClient();
  const [selected, setSelected] = useState<string[]>([]);
  const query = useQuery({queryKey: ['layer2', 'entity-resolution', 'readiness'], queryFn: getEntityResolutionReadiness, refetchInterval: 5000});
  const launch = useMutation({
    mutationFn: () => startEntityResolution(selected),
    onSuccess: () => {
      setSelected([]);
      void message.success('Đã bắt đầu Entity Resolution cho nhóm nguồn đã chọn');
      void cache.invalidateQueries({queryKey: ['layer2']});
    },
  });
  const rows = query.data?.items ?? [];
  const columns = [
    {
      title: 'Chọn', width: 72,
      render: (_: unknown, row: EntityResolutionReadinessItem) => <Checkbox aria-label={`Chọn ${row.source_display_name ?? row.source_id}`} disabled={!row.ready} checked={selected.includes(row.run_id)} onChange={event => setSelected(current => event.target.checked ? [...current, row.run_id] : current.filter(item => item !== row.run_id))} />,
    },
    {
      title: 'Nguồn', dataIndex: 'source_display_name',
      render: (value: string | null, row: EntityResolutionReadinessItem) => <div><Typography.Text strong>{value ?? row.source_id ?? 'Không xác định'}</Typography.Text><br/><Typography.Text type="secondary">Manifest v{row.manifest_version ?? '—'}</Typography.Text></div>,
    },
    {
      title: 'Tiến độ M04',
      render: (_: unknown, row: EntityResolutionReadinessItem) => <Progress size="small" percent={row.m04_total ? Math.round(row.m04_succeeded * 100 / row.m04_total) : 0} format={() => `${row.m04_succeeded}/${row.m04_total}`} status={row.m04_failed ? 'exception' : 'normal'} />,
    },
    {
      title: 'Trạng thái',
      render: (_: unknown, row: EntityResolutionReadinessItem) => row.ready ? <Tag color="green">Sẵn sàng</Tag> : <Tag color={row.m04_failed ? 'red' : 'default'}>{blockingLabels[row.blocking_reason ?? ''] ?? 'Đang chờ'}</Tag>,
    },
  ];
  const enoughSources = selected.length >= (query.data?.minimum_sources ?? 2);
  return <Card title="Khởi chạy Entity Resolution đa nguồn" extra={<Tag color="blue">M05 thủ công</Tag>}>
    <Typography.Paragraph>Layer 2 tự động xử lý từng nguồn đến hết M04. Chọn ít nhất hai nguồn đã chuẩn hóa xong để bắt đầu M05 trên cùng một cohort.</Typography.Paragraph>
    {query.error && <Alert type="error" showIcon title="Không đọc được trạng thái M04" description={(query.error as Error).message} style={{marginBottom: 12}} />}
    <Table<EntityResolutionReadinessItem> rowKey="run_id" size="small" loading={query.isLoading} dataSource={rows} columns={columns} pagination={false} locale={{emptyText: 'Chưa có source run nào'}} />
    <Button type="primary" loading={launch.isPending} disabled={!enoughSources} onClick={() => launch.mutate()} style={{marginTop: 16}}>Bắt đầu Entity Resolution ({selected.length} nguồn)</Button>
    {!enoughSources && selected.length > 0 && <Typography.Text type="secondary" style={{marginLeft: 12}}>Cần chọn ít nhất {query.data?.minimum_sources ?? 2} nguồn.</Typography.Text>}
    {launch.error && <Alert type="error" showIcon title="Không thể bắt đầu M05" description={(launch.error as Error).message} style={{marginTop: 12}} />}
  </Card>;
}

function EvaluationControls() {
  const {message} = App.useApp();
  const cache = useQueryClient();
  const [evaluationJson, setEvaluationJson] = useState(evaluationTemplate);
  const [promotionJson, setPromotionJson] = useState(promotionTemplate);
  const refresh = () => cache.invalidateQueries({queryKey: ['layer2', 'entity-resolution']});
  const evaluate = useMutation({mutationFn: () => evaluateEntityResolutionPolicy(JSON.parse(evaluationJson) as Record<string, unknown>), onSuccess: () => {void message.success('Held-out evaluation persisted'); void refresh();}});
  const promote = useMutation({mutationFn: () => promoteEntityResolutionSegment(JSON.parse(promotionJson) as Record<string, unknown>), onSuccess: () => {void message.success('Segment promotion persisted'); void refresh();}});
  return <Row gutter={[16, 16]}>
    <Col xs={24} lg={12}>
      <Card title="Run deterministic held-out evaluation">
        <Input.TextArea aria-label="Evaluation JSON" rows={14} value={evaluationJson} onChange={event => setEvaluationJson(event.target.value)} />
        <Button type="primary" loading={evaluate.isPending} onClick={() => evaluate.mutate()} style={{marginTop: 12}}>Evaluate and persist</Button>
        {evaluate.error && <Alert type="error" showIcon title={(evaluate.error as Error).message} style={{marginTop: 12}} />}
      </Card>
    </Col>
    <Col xs={24} lg={12}>
      <Card title="Promote evaluated segment">
        <Input.TextArea aria-label="Promotion JSON" rows={14} value={promotionJson} onChange={event => setPromotionJson(event.target.value)} />
        <Button loading={promote.isPending} onClick={() => promote.mutate()} style={{marginTop: 12}}>Validate evidence and promote</Button>
        {promote.error && <Alert type="error" showIcon title={(promote.error as Error).message} style={{marginTop: 12}} />}
      </Card>
    </Col>
  </Row>;
}

export function Layer2EntityResolutionPage() {
  return <div className="page-stack layer2-page">
    <div className="page-heading"><div><Typography.Text className="eyebrow">LAYER 2 · M05 GOVERNANCE</Typography.Text><Typography.Title level={1}>Entity resolution</Typography.Title><Typography.Paragraph>Inspect policy-bound members, bounded candidates, decisions, canonical snapshots, and immutable evidence.</Typography.Paragraph></div><Tag color="gold">Review-only by default</Tag></div>
    <EntityResolutionLauncher />
    <Alert type="info" showIcon title="Đang chờ quy trình review của M08" description="Wave 3 chỉ cho phép đọc review requirement; các lệnh Approve và Reject chưa được cung cấp." />
    <Row gutter={[16, 16]}>{['members', 'candidates', 'decisions', 'review_requirements'].map(name => <Col xs={24} md={6} key={name}><SummaryCard collection={name} /></Col>)}</Row>
    <Tabs items={[...collections.map(collection => ({key: collection, label: collection.replaceAll('_', ' '), children: <CollectionTable collection={collection} />})), {key: 'evaluation-controls', label: 'evaluation controls', children: <EvaluationControls />}]} />
  </div>;
}
