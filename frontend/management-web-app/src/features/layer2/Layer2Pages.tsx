import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Alert, Button, Card, Col, Descriptions, Empty, Progress, Row, Space, Statistic, Table, Tabs, Tag, Typography} from 'antd';
import {Link, useParams} from 'react-router-dom';
import {controlLayer2Run, getLayer2Entities, getLayer2Overview, getLayer2Run, getLayer2RunAssets, getLayer2RunOutputs, getLayer2Runs, getLayer2RunSteps} from '../../api/management';

const color = (state: string) => state === 'SUCCEEDED' || state === 'AVAILABLE' ? 'green' : state === 'FAILED' ? 'red' : state === 'NOT_IMPLEMENTED' || state === 'NOT_REGISTERED' || state === 'SKIPPED' ? 'default' : 'gold';
const runtimeLabel = (state: string) => state === 'NOT_IMPLEMENTED' ? 'Chưa triển khai' : state === 'NOT_REGISTERED' ? 'Chưa đăng ký worker' : state;
const failure = (error: Error) => <Alert type="error" showIcon title="Không tải được dữ liệu Layer 2" description={error.message} />;

export function Layer2OverviewPage() {
  const query = useQuery({queryKey: ['layer2', 'overview'], queryFn: getLayer2Overview, refetchInterval: 5000});
  if (query.isError) return failure(query.error);
  if (!query.data) return <Card loading />;
  const data = query.data;
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <div><Typography.Title level={2}>Tổng quan xử lý dữ liệu / Layer 2</Typography.Title><Typography.Text type="secondary">Luồng vận hành M01–M05. M06–M08 chưa thuộc phạm vi triển khai.</Typography.Text></div>
    <Row gutter={[16, 16]}>{[
      ['Tổng số run', data.total_runs], ['Đang chạy', data.running_runs], ['Thất bại', data.failed_runs],
      ['Hoàn thành M01–M05', data.completed_m01_m05_runs], ['Normalized outputs', data.normalized_outputs],
      ['Entity outputs', data.entity_outputs], ['Cần review', data.needs_review],
    ].map(([title, value]) => <Col xs={24} sm={12} lg={6} key={String(title)}><Card><Statistic title={title} value={value} /></Card></Col>)}</Row>
    <Card title="Runtime modules"><Space wrap>{Object.entries(data.runtime).map(([module, state]) => <Tag key={module} color={color(state)}>{module} · {runtimeLabel(state)}</Tag>)}</Space></Card>
  </Space>;
}

export function Layer2RunListPage() {
  const query = useQuery({queryKey: ['layer2', 'runs'], queryFn: getLayer2Runs, refetchInterval: 5000});
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <div><Typography.Title level={2}>Layer 2 Processing Runs</Typography.Title><Typography.Text type="secondary">Tách biệt với validation/discovery run của Layer 1.</Typography.Text></div>
    {query.isError && failure(query.error)}
    <Table rowKey="run_id" loading={query.isLoading} dataSource={query.data?.items ?? []} locale={{emptyText: <Empty description="Chưa có Layer 2 processing run" />}} columns={[
      {title: 'Run', dataIndex: 'run_id', render: value => <Link to={`/layer2/runs/${value}`}>{String(value).slice(0, 12)}</Link>},
      {title: 'Source', dataIndex: 'source_id', render: value => String(value ?? '—').slice(0, 12)},
      {title: 'Manifest', render: (_, item) => item.manifest_version ? `v${item.manifest_version}` : '—'},
      {title: 'Module hiện tại', dataIndex: 'current_modules', render: value => (value as string[]).join(', ') || '—'},
      {title: 'Trạng thái', dataIndex: 'state', render: value => <Tag color={color(value)}>{value}</Tag>},
      {title: 'Assets', dataIndex: 'asset_count'}, {title: 'Normalized', dataIndex: 'normalized_outputs'},
      {title: 'Entity', dataIndex: 'entity_outputs'},
    ]} />
  </Space>;
}

export function Layer2RunDetailPage() {
  const {runId = ''} = useParams();
  const cache = useQueryClient();
  const run = useQuery({queryKey: ['layer2', 'runs', runId], queryFn: () => getLayer2Run(runId), refetchInterval: q => ['PLANNED', 'RUNNING'].includes(q.state.data?.state ?? '') ? 2000 : false});
  const steps = useQuery({queryKey: ['layer2', 'runs', runId, 'steps'], queryFn: () => getLayer2RunSteps(runId)});
  const assets = useQuery({queryKey: ['layer2', 'runs', runId, 'assets'], queryFn: () => getLayer2RunAssets(runId)});
  const outputs = useQuery({queryKey: ['layer2', 'runs', runId, 'outputs'], queryFn: () => getLayer2RunOutputs(runId)});
  const command = useMutation({mutationFn: (action: 'retry' | 'cancel') => controlLayer2Run(runId, action), onSuccess: () => cache.invalidateQueries({queryKey: ['layer2', 'runs']})});
  if (run.isError) return failure(run.error);
  if (!run.data) return <Card loading />;
  const total = Object.values(run.data.step_counts).reduce((sum, value) => sum + value, 0);
  const done = (run.data.step_counts.SUCCEEDED ?? 0) + (run.data.step_counts.SKIPPED ?? 0) + (run.data.step_counts.FAILED ?? 0);
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <div><Typography.Title level={2}>Layer 2 run {runId.slice(0, 12)}</Typography.Title>{run.data.completion_label && <Tag color="green">{run.data.completion_label}</Tag>}</div>
    <Card><Progress percent={total ? Math.round(done * 100 / total) : 0} status={run.data.state === 'FAILED' ? 'exception' : run.data.state === 'SUCCEEDED' ? 'success' : 'active'} /><Descriptions column={1} items={[
      {key: 'state', label: 'Trạng thái', children: <Tag color={color(run.data.state)}>{run.data.state}</Tag>},
      {key: 'manifest', label: 'Manifest', children: `${run.data.manifest_id ?? '—'} · v${run.data.manifest_version ?? '—'}`},
      {key: 'policy', label: 'Workflow policy', children: `${run.data.policy_id ?? '—'} / ${run.data.policy_version ?? '—'}`},
      {key: 'correlation', label: 'Correlation ID', children: run.data.correlation_id},
    ]} /><Space><Button danger disabled={['SUCCEEDED', 'FAILED', 'CANCELLED'].includes(run.data.state)} onClick={() => command.mutate('cancel')}>Hủy run</Button><Button type="primary" disabled={!['FAILED', 'CANCELLED'].includes(run.data.state)} onClick={() => command.mutate('retry')}>Replay handoff</Button></Space></Card>
    <Card title="Pipeline M01–M05"><Space wrap><Tag color="blue">M01 Orchestration</Tag><Tag>M02 Ingestion hoặc M03 Extraction</Tag><Tag>M04 Normalization</Tag><Tag>M05 Entity Resolution</Tag></Space><Table style={{marginTop: 16}} rowKey={item => String(item.step_run_id)} loading={steps.isLoading} dataSource={steps.data?.items ?? []} pagination={false} columns={[
      {title: 'Module', dataIndex: 'module_owner'}, {title: 'Operation', dataIndex: 'operation'},
      {title: 'State', dataIndex: 'state', render: value => <Tag color={color(String(value))}>{String(value)}</Tag>},
      {title: 'Attempt', dataIndex: 'attempt'}, {title: 'Outputs', dataIndex: 'output_count'},
    ]} /></Card>
    <Tabs items={[
      {key: 'assets', label: 'Asset branches', children: <pre>{JSON.stringify(assets.data?.items ?? [], null, 2)}</pre>},
      {key: 'outputs', label: 'Outputs & provenance', children: <pre>{JSON.stringify(outputs.data?.items ?? [], null, 2)}</pre>},
      {key: 'review', label: 'Entity Resolution', children: <Alert type="info" showIcon title="Kết quả NEEDS_REVIEW chỉ đọc" description="M08 review workflow chưa triển khai; không có nút phê duyệt giả." />},
    ]} />
  </Space>;
}

export function Layer2EntitiesPage() {
  const query = useQuery({queryKey: ['layer2', 'entities'], queryFn: getLayer2Entities});
  return <Space orientation="vertical" size="large" style={{width: '100%'}}><div><Typography.Title level={2}>Entities / Resolution results</Typography.Title><Typography.Text type="secondary">Projection chỉ đọc từ output M05; auto-link không được bật.</Typography.Text></div>{query.isError && failure(query.error)}<Table rowKey={item => String(item.entity_id)} loading={query.isLoading} dataSource={query.data?.items ?? []} locale={{emptyText: <Empty description="Chưa có output M05" />}} columns={[
    {title: 'Entity / artifact', dataIndex: 'entity_id'}, {title: 'Kind', dataIndex: 'artifact_kind'},
    {title: 'Decision', dataIndex: 'decision', render: value => <Tag color="gold">{String(value)}</Tag>},
    {title: 'Run', dataIndex: 'run_id', render: value => <Link to={`/layer2/runs/${value}`}>{String(value).slice(0, 12)}</Link>},
  ]} /></Space>;
}
