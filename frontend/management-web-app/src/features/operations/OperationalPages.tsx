import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {
  Alert, Button, Card, Descriptions, Empty, Input, Progress, Select, Space,
  Table, Tag, Timeline, Typography,
} from 'antd';
import {useMemo, useState} from 'react';
import {Link, useParams} from 'react-router-dom';
import {
  cancelRun, decideCandidate, getAsset, getAssets, getAudit, getCandidate, getCandidates,
  getManifests, getRun, getRuns, publishCandidate, retryRun, reviewCandidateAsset,
} from '../../api/management';

const color = (value: string) => value === 'ELIGIBLE' || value === 'SUCCEEDED' || value === 'APPROVED'
  ? 'green'
  : value === 'NEEDS_REVIEW' || value === 'RUNNING' || value === 'PENDING_APPROVAL'
    ? 'gold'
    : value === 'OUT_OF_SCOPE' || value === 'FAILED' || value === 'REJECTED' ? 'red' : 'blue';

const failure = (error: Error) => (
  <Alert type="error" showIcon title="Không tải được dữ liệu" description={error.message} />
);

export function AssetExplorerPage() {
  const query = useQuery({queryKey: ['assets'], queryFn: getAssets});
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <Typography.Title level={2}>Tài sản & mô hình dữ liệu</Typography.Title>
    <Typography.Text type="secondary">Metadata kỹ thuật; không hiển thị nội dung bản ghi hoặc tệp.</Typography.Text>
    {query.isError && failure(query.error)}
    <Table rowKey="asset_id" loading={query.isLoading} dataSource={query.data?.items ?? []} locale={{emptyText: <Empty description="Chưa có tài sản được discovery" />}} columns={[
      {title: 'Hierarchy', render: (_, item) => <Link to={`/assets/${item.asset_id}`}>{item.hierarchy.map(node => String(node.label ?? '')).join(' / ')}</Link>},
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
      {key: 'path', label: 'Hierarchy', children: asset.hierarchy.map(node => String(node.label ?? '')).join(' / ')},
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
        {title: 'Tiến độ', dataIndex: 'progress', render: value => <Progress percent={value} size="small" />},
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
      <Progress percent={run.progress} status={run.state === 'FAILED' ? 'exception' : run.state === 'SUCCEEDED' ? 'success' : 'active'} />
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
      {run.allowed_actions.includes('LEGACY_LOCK_NOTICE') && (
      <Alert type="info" showIcon title="Action đang khóa" description="Cancel/retry chỉ được bật sau khi identity đến từ phiên đăng nhập tin cậy, không từ role header do browser tự khai báo." />
      )}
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
  const refresh = () => client.invalidateQueries({queryKey: ['candidates']});
  const mutation = useMutation({mutationFn: (action: 'approve' | 'reject' | 'request-changes') => decideCandidate(candidateId, action, reason, query.data?.decision_version ?? -1), onSuccess: refresh});
  const review = useMutation({mutationFn: ({assetId, decision}: {assetId: string; decision: 'ELIGIBLE' | 'OUT_OF_SCOPE'}) => reviewCandidateAsset(candidateId, assetId, decision, reason, query.data?.decision_version ?? -1), onSuccess: refresh});
  const publication = useMutation({mutationFn: () => publishCandidate(candidateId, query.data?.expected_manifest_version ?? -1, reason), onSuccess: refresh});
  if (query.isError) return failure(query.error);
  if (!query.data) return <Card loading />;
  const candidate = query.data;
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <Typography.Title level={2}>Candidate review</Typography.Title>
    <Descriptions bordered items={[
      {key: 'state', label: 'Trạng thái', children: <Tag color={color(candidate.state)}>{candidate.state}</Tag>},
      {key: 'gate', label: 'Publication gate', children: candidate.publication_gate},
      {key: 'source', label: 'Source', children: candidate.source_id},
    ]} />
    <Table rowKey="asset_id" dataSource={candidate.assets} columns={[
      {title: 'Asset', render: (_, item) => item.hierarchy.map(node => String(node.label ?? '')).join(' / ')},
      {title: 'Eligibility', dataIndex: 'eligibility_state', render: value => <Tag color={color(value)}>{value}</Tag>},
      {title: 'Fact', dataIndex: 'fact_origin'},
      {title: 'HITL', render: (_, item) => item.eligibility_state === 'NEEDS_REVIEW' ? <Space><Button size="small" onClick={() => review.mutate({assetId: item.asset_id, decision: 'ELIGIBLE'})}>Xác nhận</Button><Button size="small" danger onClick={() => review.mutate({assetId: item.asset_id, decision: 'OUT_OF_SCOPE'})}>Loại bỏ</Button></Space> : 'Đã phân loại'},
    ]} />
    <Input aria-label="Lý do quyết định" value={reason} onChange={event => setReason(event.target.value)} />
    <Space wrap>
      <Button type="primary" disabled={!candidate.allowed_actions?.includes('APPROVE')} loading={mutation.isPending} onClick={() => mutation.mutate('approve')}>Phê duyệt</Button>
      <Button disabled={!candidate.allowed_actions?.includes('REQUEST_CHANGES')} onClick={() => mutation.mutate('request-changes')}>Yêu cầu chỉnh sửa</Button>
      <Button danger disabled={!candidate.allowed_actions?.includes('REJECT')} onClick={() => mutation.mutate('reject')}>Từ chối</Button>
      <Button type="primary" disabled={!candidate.allowed_actions?.includes('PUBLISH')} loading={publication.isPending} onClick={() => publication.mutate()}>Publish manifest</Button>
    </Space>
    {(mutation.error || review.error || publication.error) && failure((mutation.error || review.error || publication.error) as Error)}
    {publication.data && <Alert type="success" showIcon title={`Manifest v${publication.data.manifest_version} đã publish`} description={`Receipt: ${publication.data.receipt_id} · Layer 2: ${publication.data.handoff.delivery_state}`} />}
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
