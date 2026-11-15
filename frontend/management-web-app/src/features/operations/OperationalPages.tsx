import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {
  Alert, Button, Card, Descriptions, Empty, Input, Popconfirm, Progress, Select, Space,
  Table, Tag, Timeline, Typography,
} from 'antd';
import {useMemo, useState} from 'react';
import {Link, useParams} from 'react-router-dom';
import {
  cancelRun, decideCandidate, getAsset, getAssets, getAudit, getCandidate, getCandidates,
  getConnectors, getLayer2Runs, getManifests, getRun, getRuns, getSources,
  processLayer2Manifest, publishCandidate, retryRun, reviewCandidateAsset,
} from '../../api/management';
import type {ConnectorDefinition} from '../management/model';
import type {Asset} from './model';

const color = (value: string) => value === 'ELIGIBLE' || value === 'SUCCEEDED' || value === 'APPROVED'
  ? 'green'
  : value === 'NEEDS_REVIEW' || value === 'RUNNING' || value === 'PENDING_APPROVAL'
    ? 'gold'
    : value === 'OUT_OF_SCOPE' || value === 'FAILED' || value === 'REJECTED' ? 'red' : 'blue';

const failure = (error: Error) => (
  <Alert type="error" showIcon title="Không tải được dữ liệu" description={error.message} />
);

function readableValue(value: unknown) {
  return typeof value === 'string' && value.trim() ? value.trim() : undefined;
}

const connectorDataTypeFallbacks: Record<string, string> = {
  mongodb: 'nosql',
  dynamodb: 'nosql',
  cassandra: 'nosql',
  's3-compatible': 'unstructured file',
  'google-drive': 'unstructured file',
  sharepoint: 'unstructured file',
  postgresql: 'relational',
  mysql: 'relational',
  snowflake: 'data warehouse',
  bigquery: 'data warehouse',
  kafka: 'streaming',
  salesforce: 'crm',
  'rest-api': 'api',
  tableau: 'bi',
  'power-bi': 'bi',
};

const categoryDataTypes: Record<ConnectorDefinition['native_category'], string> = {
  NOSQL_DATABASE: 'nosql',
  OBJECT_STORAGE: 'unstructured file',
  COLLABORATIVE_FILE_STORAGE: 'unstructured file',
  ENTERPRISE_DOCUMENT_STORAGE: 'unstructured file',
  RELATIONAL_DATABASE: 'relational',
  CLOUD_DATA_WAREHOUSE: 'data warehouse',
  STREAMING_MESSAGING: 'streaming',
  SAAS_CRM: 'crm',
  API: 'api',
  BI_DASHBOARD: 'bi',
};

function connectorFromProvenance(value: unknown) {
  if (!value || typeof value !== 'object') return undefined;
  const provenance = value as Record<string, unknown>;
  const explicit = readableValue(provenance.connector_key);
  if (explicit) return explicit.toLocaleLowerCase();
  const adapter = provenance.adapter;
  if (!adapter || typeof adapter !== 'object') return undefined;
  const adapterKey = readableValue((adapter as Record<string, unknown>).key);
  return adapterKey?.replace(/-metadata$/, '').toLocaleLowerCase();
}

export function assetTypeConnector(
  asset: Asset,
  sourceConnectors: ReadonlyMap<string, string> = new Map(),
  connectorDataTypes: ReadonlyMap<string, string> = new Map(),
) {
  const connector = connectorFromProvenance(asset.provenance)
    ?? connectorFromProvenance(asset.candidate_provenance)
    ?? sourceConnectors.get(asset.source_id)
    ?? 'unknown';
  const dataType = connectorDataTypes.get(connector)
    ?? connectorDataTypeFallbacks[connector]
    ?? (['DRIVE', 'ROOT', 'FOLDER', 'FILE'].includes(asset.kind) ? 'unstructured file' : 'unknown');
  return `${dataType} - ${connector}`;
}

export function filterAssetsByType(
  assets: Asset[],
  filter?: string,
  sourceConnectors?: ReadonlyMap<string, string>,
  connectorDataTypes?: ReadonlyMap<string, string>,
) {
  return filter
    ? assets.filter(asset => assetTypeConnector(asset, sourceConnectors, connectorDataTypes) === filter)
    : assets;
}

function assetPath(asset: Asset) {
  const explicitPath = readableValue(asset.technical_metadata.path);
  if (explicitPath) return explicitPath;
  const segments = asset.hierarchy.map(node => readableValue(node.label)
    ?? readableValue(node.name)
    ?? readableValue(node.identity)).filter((value): value is string => Boolean(value));
  return segments.map((segment, index) => {
    const parent = segments[index - 1];
    if (!parent) return segment;
    for (const separator of ['.', '/', ':']) {
      const prefix = `${parent}${separator}`;
      if (segment.startsWith(prefix)) return segment.slice(prefix.length);
    }
    return segment;
  }).join(' / ') || asset.identity;
}

function assetName(asset: Asset) {
  const metadata = asset.technical_metadata;
  for (const key of ['name', 'file_name', 'collection', 'index_name', 'table', 'database']) {
    const value = readableValue(metadata[key]);
    if (value) return value;
  }
  const path = assetPath(asset);
  return path.split(/[/\\]/).filter(Boolean).at(-1) ?? asset.identity;
}

function AssetIdentity({asset, link = false}: {asset: Asset; link?: boolean}) {
  const name = assetName(asset);
  const title = link ? <Link to={`/assets/${asset.asset_id}`}>{name}</Link> : name;
  return <Space orientation="vertical" size={2}>
    <Space size={4}><Tag variant="filled">{asset.kind}</Tag><Typography.Text strong>{title}</Typography.Text></Space>
    <Typography.Text type="secondary">{assetPath(asset)}</Typography.Text>
  </Space>;
}

export function AssetExplorerPage() {
  const query = useQuery({queryKey: ['assets'], queryFn: getAssets});
  const connectorsQuery = useQuery({queryKey: ['connectors'], queryFn: getConnectors});
  const sourcesQuery = useQuery({queryKey: ['sources'], queryFn: getSources});
  const [typeConnector, setTypeConnector] = useState<string>();
  const assets = useMemo(() => query.data?.items ?? [], [query.data]);
  const sourceConnectors = useMemo(() => new Map(
    (sourcesQuery.data?.items ?? []).map(source => [source.source_id, source.connector_key]),
  ), [sourcesQuery.data]);
  const connectorDataTypes = useMemo(() => new Map(
    (connectorsQuery.data?.items ?? []).map(connector => [connector.key, categoryDataTypes[connector.native_category]]),
  ), [connectorsQuery.data]);
  const typeConnectorOptions = useMemo(() => [...new Set([
    ...(connectorsQuery.data?.items ?? []).map(connector => `${categoryDataTypes[connector.native_category]} - ${connector.key}`),
    ...assets.map(asset => assetTypeConnector(asset, sourceConnectors, connectorDataTypes)),
  ])]
    .sort((left, right) => left.localeCompare(right))
    .map(value => ({value, label: value})), [assets, connectorDataTypes, connectorsQuery.data, sourceConnectors]);
  const filteredAssets = useMemo(
    () => filterAssetsByType(assets, typeConnector, sourceConnectors, connectorDataTypes),
    [assets, connectorDataTypes, sourceConnectors, typeConnector],
  );
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <Typography.Title level={2}>Tài sản & mô hình dữ liệu</Typography.Title>
    <Typography.Text type="secondary">Metadata kỹ thuật; không hiển thị nội dung bản ghi hoặc tệp.</Typography.Text>
    <Space wrap>
      <Select
        aria-label="Lọc loại dữ liệu và connector"
        allowClear
        showSearch
        optionFilterProp="label"
        placeholder="Loại dữ liệu - connector"
        style={{minWidth: 280}}
        loading={connectorsQuery.isLoading || sourcesQuery.isLoading}
        value={typeConnector}
        onChange={setTypeConnector}
        options={typeConnectorOptions}
      />
      <Typography.Text type="secondary">Hiển thị {filteredAssets.length}/{assets.length} tài sản</Typography.Text>
    </Space>
    {query.isError && failure(query.error)}
    <Table rowKey="asset_id" loading={query.isLoading} dataSource={filteredAssets} locale={{emptyText: <Empty description={assets.length ? "Không có tài sản phù hợp bộ lọc" : "Chưa có tài sản được discovery"} />}} columns={[
      {title: 'Hierarchy', render: (_, item) => <AssetIdentity asset={item} link />},
      {title: 'Loại dữ liệu - connector', render: (_, item) => <Tag>{assetTypeConnector(item, sourceConnectors, connectorDataTypes)}</Tag>},
      {title: 'Fact', dataIndex: 'fact_origin', render: value => <Tag>{value}</Tag>},
      {title: 'Eligibility', dataIndex: 'eligibility_state', render: value => <Tag color={color(value)}>{value}</Tag>},
      {title: 'Lý do', dataIndex: 'eligibility_reason'},
    ]} />
  </Space>;
}

export function AssetDetailPage() {
  const {assetId = ''} = useParams();
  const query = useQuery({queryKey: ['assets', assetId], queryFn: () => getAsset(assetId)});
  if (query.isError) return failure(query.error);
  if (!query.data) return <Card loading />;
  const asset = query.data;
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <Typography.Title level={2}>Chi tiết tài sản</Typography.Title>
    <Descriptions bordered column={1} items={[
      {key: 'path', label: 'Hierarchy', children: <AssetIdentity asset={asset} />},
      {key: 'eligibility', label: 'Eligibility', children: <Tag color={color(asset.eligibility_state)}>{asset.eligibility_state}</Tag>},
      {key: 'origin', label: 'Nguồn fact', children: asset.fact_origin},
      {key: 'reason', label: 'Evidence / lý do', children: asset.eligibility_reason ?? '—'},
    ]} />
    <Card title="Technical metadata"><pre>{JSON.stringify(asset.technical_metadata, null, 2)}</pre></Card>
  </Space>;
}

export function RunListPage() {
  const query = useQuery({queryKey: ['runs'], queryFn: getRuns, refetchInterval: 5000});
  const [state, setState] = useState<string>();
  const [search, setSearch] = useState('');
  const data = useMemo(() => (query.data?.items ?? []).filter(item =>
    (!state || item.state === state) &&
    (!search || `${item.run_id} ${item.source_id} ${item.correlation_id}`.toLowerCase().includes(search.toLowerCase()))
  ), [query.data, state, search]);
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <Typography.Title level={2}>Vận hành / Runs</Typography.Title>
    <Space wrap>
      <Input.Search aria-label="Tìm run" allowClear placeholder="Run, source hoặc correlation ID" value={search} onChange={event => setSearch(event.target.value)} />
      <Select aria-label="Lọc trạng thái run" allowClear placeholder="Trạng thái" value={state} onChange={setState} options={['QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED', 'CANCELLED'].map(value => ({value, label: value}))} />
    </Space>
    {query.isError && failure(query.error)}
    <div role="region" aria-label="Danh sách run có thể cuộn ngang" tabIndex={0} style={{overflowX: 'auto'}}>
      <Table style={{minWidth: 900}} rowKey="run_id" loading={query.isLoading} dataSource={data} locale={{emptyText: <Empty description="Chưa có run" />}} pagination={{pageSize: 10}} columns={[
        {title: 'Run', dataIndex: 'run_id', render: value => <Link to={`/operations/runs/${value}`}>{String(value).slice(0, 12)}</Link>},
        {title: 'Loại', dataIndex: 'kind'},
        {title: 'Trạng thái', dataIndex: 'state', render: value => <Tag color={color(value)}>{value}</Tag>},
        {title: 'Tiến độ', dataIndex: 'progress', render: (value, item) => <Progress aria-label={`Tiến độ run ${item.run_id}`} percent={value} size="small" />},
        {title: 'Bắt đầu', dataIndex: 'created_at', render: value => new Date(value).toLocaleString('vi-VN')},
        {title: 'Correlation ID', dataIndex: 'correlation_id'},
      ]} />
    </div>
  </Space>;
}

export function RunDetailPage() {
  const {runId = ''} = useParams();
  const queryClient = useQueryClient();
  const query = useQuery({queryKey: ['runs', runId], queryFn: () => getRun(runId), refetchInterval: q => ['QUEUED', 'RUNNING'].includes(q.state.data?.state ?? '') ? 1500 : false});
  const command = useMutation({
    mutationFn: (action: 'CANCEL' | 'RETRY') => action === 'CANCEL' ? cancelRun(runId) : retryRun(runId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({queryKey: ['runs']});
    },
  });
  if (query.isError) return failure(query.error);
  if (!query.data) return <Card loading />;
  const run = query.data;
  const history = (run as typeof run & {step_history?: Array<{step: string; at: string}>}).step_history ?? [];
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <Typography.Title level={2}>Run {run.run_id.slice(0, 12)}</Typography.Title>
    <Card>
      <Progress aria-label={`Tiến độ run ${run.run_id}`} percent={run.progress} status={run.state === 'FAILED' ? 'exception' : run.state === 'SUCCEEDED' ? 'success' : 'active'} />
      <Descriptions column={1} items={[
        {key: 'state', label: 'Trạng thái', children: run.state},
        {key: 'step', label: 'Bước hiện tại', children: run.current_step},
        {key: 'source', label: 'Source', children: run.source_id},
        {key: 'correlation', label: 'Correlation ID', children: run.correlation_id},
      ]} />
      <Space wrap>
        <Button danger disabled={!run.allowed_actions.includes('CANCEL')} loading={command.isPending} onClick={() => command.mutate('CANCEL')}>Cancel</Button>
        <Button type="primary" disabled={!run.allowed_actions.includes('RETRY')} loading={command.isPending} onClick={() => command.mutate('RETRY')}>Retry</Button>
      </Space>
      {command.isError && failure(command.error)}
    </Card>
    <Card title="Lịch sử bước"><Timeline items={history.map(item => ({children: `${item.step} · ${new Date(item.at).toLocaleString('vi-VN')}`}))} /></Card>
  </Space>;
}

export function ApprovalListPage() {
  const query = useQuery({queryKey: ['candidates'], queryFn: getCandidates});
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <Typography.Title level={2}>Phê duyệt publication</Typography.Title>
    {query.isError && failure(query.error)}
    <Table rowKey="candidate_id" loading={query.isLoading} dataSource={query.data?.items ?? []} locale={{emptyText: <Empty description="Không có candidate chờ duyệt" />}} columns={[
      {title: 'Candidate', dataIndex: 'candidate_id', render: value => <Link to={`/approvals/${value}`}>{String(value).slice(0, 12)}</Link>},
      {title: 'Source', dataIndex: 'source_id'},
      {title: 'Trạng thái', dataIndex: 'state', render: value => <Tag color={color(value)}>{value}</Tag>},
      {title: 'Publication gate', dataIndex: 'publication_gate'},
      {title: 'Version kỳ vọng', dataIndex: 'expected_manifest_version'},
    ]} />
  </Space>;
}

export function ApprovalDetailPage() {
  const {candidateId = ''} = useParams();
  const client = useQueryClient();
  const [reason, setReason] = useState('Đã kiểm tra evidence kỹ thuật');
  const query = useQuery({queryKey: ['candidates', candidateId], queryFn: () => getCandidate(candidateId)});
  const manifests = useQuery({queryKey: ['manifests', query.data?.source_id], queryFn: () => getManifests(query.data?.source_id ?? ''), enabled: Boolean(query.data?.source_id)});
  const layer2Runs = useQuery({queryKey: ['layer2', 'runs'], queryFn: getLayer2Runs});
  const refresh = async () => {
    await Promise.all([
      client.invalidateQueries({queryKey: ['candidates']}),
      client.invalidateQueries({queryKey: ['manifests']}),
      client.invalidateQueries({queryKey: ['layer2', 'runs']}),
    ]);
  };
  const mutation = useMutation({mutationFn: (action: 'approve' | 'reject' | 'request-changes') => decideCandidate(candidateId, action, reason, query.data?.decision_version ?? -1), onSuccess: refresh});
  const review = useMutation({mutationFn: ({assetId, decision}: {assetId: string; decision: 'ELIGIBLE' | 'OUT_OF_SCOPE'}) => reviewCandidateAsset(candidateId, assetId, decision, reason, query.data?.decision_version ?? -1), onSuccess: refresh});
  const candidate = query.data;
  const sourceLayer2Run = layer2Runs.data?.items.find(item => item.source_id === candidate?.source_id);
  const currentManifest = manifests.data?.items.find(item => item.status === 'CURRENT' && item.candidate_id === candidate?.candidate_id)
    ?? manifests.data?.items.find(item => item.status === 'CURRENT');
  const canCreateManifest = candidate?.allowed_actions?.includes('PUBLISH') ?? false;
  const canRehandoffManifest = candidate?.state === 'PUBLISHED' && Boolean(currentManifest);
  const canPublishToLayer2 = !sourceLayer2Run && (canCreateManifest || canRehandoffManifest);
  const publication = useMutation({
    mutationFn: async () => {
      if (canCreateManifest && candidate) return {kind: 'PUBLISHED' as const, result: await publishCandidate(candidateId, candidate.expected_manifest_version, reason)};
      if (canRehandoffManifest && currentManifest) return {kind: 'REHANDOFF' as const, result: await processLayer2Manifest(String(currentManifest.manifest_id))};
      throw new Error('Source chưa đủ điều kiện publish hoặc đã có process ở Layer 2.');
    },
    onSuccess: refresh,
  });
  if (query.isError) return failure(query.error);
  if (!candidate) return <Card loading />;
  const eligibleCount = candidate.assets.filter(item => item.eligibility_state === 'ELIGIBLE').length;
  const outOfScopeCount = candidate.assets.filter(item => item.eligibility_state === 'OUT_OF_SCOPE').length;
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <Typography.Title level={2}>Candidate review</Typography.Title>
    <Descriptions bordered items={[
      {key: 'state', label: 'Trạng thái', children: <Tag color={color(candidate.state)}>{candidate.state}</Tag>},
      {key: 'gate', label: 'Publication gate', children: candidate.publication_gate},
      {key: 'source', label: 'Source', children: candidate.source_id},
    ]} />
    <Alert type="info" showIcon title={`Quyết định cấp candidate · ${candidate.assets.length} tài sản`} description={
      <>Ba nút quyết định bên dưới áp dụng cho <strong>toàn bộ candidate</strong>, không phải riêng một dòng. Phê duyệt sẽ cho phép publish {eligibleCount} tài sản ELIGIBLE; {outOfScopeCount} tài sản OUT_OF_SCOPE sẽ không được publish. Dùng cột HITL để xử lý riêng từng tài sản NEEDS_REVIEW.</>
    } />
    {candidate.publication_blockers?.includes('BUSINESS_OWNER_REQUIRED') && <Alert type="warning" showIcon title="Chưa thể publish manifest" description={<>Source chưa có business owner. Hãy thiết lập owner tại <Link to={`/sources/${candidate.source_id}`}>chi tiết source</Link> trước khi publish.</>} />}
    {sourceLayer2Run && <Alert type="info" showIcon title="Source đã có process ở Layer 2" description="Xóa process hiện tại trước nếu bạn muốn publish lại manifest cho source này." action={<Link to={`/layer2/runs/${sourceLayer2Run.run_id}`}>Mở process</Link>} />}
    {!sourceLayer2Run && canRehandoffManifest && <Alert type="success" showIcon title="Có thể publish lại vào Layer 2" description="Process cũ đã được xóa. Manifest hiện hành vẫn còn và có thể được handoff lại mà không tạo thêm manifest trùng lặp." />}
    <Table rowKey="asset_id" dataSource={candidate.assets} columns={[
      {title: 'Tài sản', render: (_, item) => <AssetIdentity asset={item} link />},
      {title: 'Eligibility', dataIndex: 'eligibility_state', render: value => <Tag color={color(value)}>{value}</Tag>},
      {title: 'Fact', dataIndex: 'fact_origin'},
      {title: 'HITL', render: (_, item) => item.eligibility_state === 'NEEDS_REVIEW' ? <Space><Button size="small" onClick={() => review.mutate({assetId: item.asset_id, decision: 'ELIGIBLE'})}>Xác nhận</Button><Button size="small" danger onClick={() => review.mutate({assetId: item.asset_id, decision: 'OUT_OF_SCOPE'})}>Loại bỏ</Button></Space> : 'Đã phân loại'},
    ]} />
    <Input aria-label="Lý do quyết định" value={reason} onChange={event => setReason(event.target.value)} />
    <Space wrap>
      <Popconfirm title="Phê duyệt toàn bộ candidate?" description={`${eligibleCount} tài sản ELIGIBLE sẽ đủ điều kiện publish.`} onConfirm={() => mutation.mutate('approve')} okText="Phê duyệt" cancelText="Hủy">
        <Button type="primary" disabled={!candidate.allowed_actions?.includes('APPROVE')} loading={mutation.isPending}>Phê duyệt candidate</Button>
      </Popconfirm>
      <Popconfirm title="Yêu cầu chỉnh sửa candidate?" description="Candidate hiện tại sẽ kết thúc; cần điều chỉnh nguồn/cấu hình và chạy discovery mới." onConfirm={() => mutation.mutate('request-changes')} okText="Yêu cầu chỉnh sửa" cancelText="Hủy">
        <Button disabled={!candidate.allowed_actions?.includes('REQUEST_CHANGES')} loading={mutation.isPending}>Yêu cầu sửa candidate</Button>
      </Popconfirm>
      <Popconfirm title="Từ chối toàn bộ candidate?" description="Không tài sản nào trong candidate này có thể được publish." onConfirm={() => mutation.mutate('reject')} okText="Từ chối" cancelText="Hủy">
        <Button danger disabled={!candidate.allowed_actions?.includes('REJECT')} loading={mutation.isPending}>Từ chối candidate</Button>
      </Popconfirm>
      <Button type="primary" disabled={!canPublishToLayer2 || layer2Runs.isLoading || manifests.isLoading} loading={publication.isPending} onClick={() => publication.mutate()}>{canRehandoffManifest ? 'Publish lại vào Layer 2' : 'Publish manifest'}</Button>
    </Space>
    {mutation.error && <Alert type="error" showIcon title="Không thực hiện được quyết định candidate" description={mutation.error.message} />}
    {review.error && <Alert type="error" showIcon title="Không cập nhật được tài sản" description={review.error.message} />}
    {publication.error && <Alert type="error" showIcon title="Không publish được manifest" description={publication.error.message} />}
    {mutation.data && <Alert type="success" showIcon title={`Candidate đã chuyển sang ${mutation.data.state}`} />}
    {publication.data?.kind === 'PUBLISHED' && <Alert type="success" showIcon title={`Manifest v${String((publication.data.result as Record<string, unknown>).manifest_version)} đã publish`} description="Manifest đã được tạo và xếp hàng xử lý ở Layer 2." />}
    {publication.data?.kind === 'REHANDOFF' && <Alert type="success" showIcon title="Manifest đã được publish lại vào Layer 2" description="Một process Layer 2 mới đang được tạo từ manifest hiện hành." />}
    <Card title="Manifest history">
      <Table rowKey={item => String(item.manifest_id)} loading={manifests.isLoading} dataSource={manifests.data?.items ?? []} pagination={false} columns={[
        {title: 'Version', dataIndex: 'manifest_version'},
        {title: 'Status', dataIndex: 'status', render: value => <Tag>{String(value)}</Tag>},
        {title: 'Handoff', dataIndex: 'handoff_state', render: value => <Tag>{String(value ?? 'UNAVAILABLE')}</Tag>},
        {title: 'Published', dataIndex: 'published_at', render: value => new Date(String(value)).toLocaleString('vi-VN')},
      ]} />
    </Card>
  </Space>;
}

export function AuditPage() {
  const query = useQuery({queryKey: ['audit'], queryFn: getAudit});
  const [search, setSearch] = useState('');
  const data = useMemo(() => (query.data?.items ?? []).filter(item => !search || `${item.actor} ${item.action} ${item.resource} ${item.outcome} ${item.correlation_id}`.toLowerCase().includes(search.toLowerCase())), [query.data, search]);
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <Typography.Title level={2}>Nhật ký kiểm toán</Typography.Title>
    <Input.Search aria-label="Lọc nhật ký" allowClear placeholder="Actor, action, resource hoặc correlation ID" value={search} onChange={event => setSearch(event.target.value)} />
    {query.isError && failure(query.error)}
    <div role="region" aria-label="Nhật ký kiểm toán có thể cuộn ngang" tabIndex={0} style={{overflowX: 'auto'}}>
      <Table style={{minWidth: 1000}} rowKey={item => String(item.audit_id)} loading={query.isLoading} dataSource={data} pagination={{pageSize: 10}} locale={{emptyText: <Empty description="Chưa có audit event" />}} columns={[
        {title: 'Thời gian', dataIndex: 'timestamp', render: value => new Date(String(value)).toLocaleString('vi-VN')},
        {title: 'Actor', dataIndex: 'actor'},
        {title: 'Action', dataIndex: 'action'},
        {title: 'Resource', dataIndex: 'resource'},
        {title: 'Outcome', dataIndex: 'outcome', render: value => <Tag>{String(value)}</Tag>},
        {title: 'Lý do an toàn', dataIndex: 'reason'},
        {title: 'Correlation ID', dataIndex: 'correlation_id'},
      ]} />
    </div>
  </Space>;
}
