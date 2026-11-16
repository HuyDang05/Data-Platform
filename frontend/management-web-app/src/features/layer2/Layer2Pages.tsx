import {AlertOutlined, ApartmentOutlined, DatabaseOutlined, DeleteOutlined, FileSearchOutlined, HistoryOutlined, NodeIndexOutlined, ReloadOutlined, SafetyCertificateOutlined} from '@ant-design/icons';
import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Alert, App, Button, Card, Col, Descriptions, Drawer, Empty, Input, Progress, Row, Select, Space, Statistic, Switch, Table, Tabs, Tag, Tooltip, Typography} from 'antd';
import type {ColumnsType} from 'antd/es/table';
import {useMemo, useState} from 'react';
import type {ReactNode} from 'react';
import {Link, useNavigate, useParams} from 'react-router-dom';
import {controlLayer2Run, deleteLayer2Process, getLayer2Capabilities, getLayer2Entities, getLayer2Overview, getLayer2Run, getLayer2RunAssets, getLayer2RunOutputs, getLayer2Runs, getLayer2RunSteps} from '../../api/management';
import type {Layer2Artifact, Layer2Asset, Layer2Entity, Layer2Run, Layer2Step} from './model';
import {artifactLabels, groupRunLineages, HelpLabel, OperationLabel, ShortId, StatusTag, terminalStepCount, totalStepCount} from './Layer2Ui';

const failure = (error: Error) => <Alert type="error" showIcon title="Không tải được dữ liệu Layer 2" description={error.message} />;
const moduleNames: Record<string, string> = {
  'L2-M01': 'Điều phối workflow', 'L2-M02': 'Đọc dữ liệu MongoDB', 'L2-M03': 'Trích xuất tài liệu',
  'L2-M04': 'Làm sạch & chuẩn hóa', 'L2-M05': 'Phân giải thực thể', 'L2-M06': 'Trích xuất ngữ nghĩa',
  'L2-M07': 'Chia đoạn & embedding', 'L2-M08': 'Kiểm tra & human review',
};
const dataKindLabel = (kind: string) => kind === 'MONGODB_DOCUMENTS' ? 'MongoDB collection' : kind === 'FILE_BYTES' ? 'Tệp tài liệu' : kind;
const formatDate = (value?: string | null) => value ? new Date(value).toLocaleString('vi-VN') : 'Không có dữ liệu';
type ProcessAction = 'restart' | 'delete';

function PageHeading({eyebrow, title, description, actions}: {eyebrow: string; title: string; description: string; actions?: ReactNode}) {
  return <div className="page-heading"><div><Typography.Text className="eyebrow">{eyebrow}</Typography.Text><Typography.Title level={1}>{title}</Typography.Title><Typography.Paragraph>{description}</Typography.Paragraph></div>{actions}</div>;
}

export function Layer2OverviewPage() {
  const query = useQuery({queryKey: ['layer2', 'overview'], queryFn: getLayer2Overview, refetchInterval: 5000});
  const capabilities = useQuery({queryKey: ['layer2', 'capabilities'], queryFn: getLayer2Capabilities, refetchInterval: 10000});
  if (query.isError) return failure(query.error);
  if (!query.data) return <Card loading />;
  const data = query.data;
  const moduleCapabilities = capabilities.data?.module_statuses ?? {};
  const statusRows = Object.keys(moduleCapabilities).length
    ? Object.entries(moduleCapabilities)
    : Object.entries(data.runtime).map(([module, runtimeStatus]) => [module, {
        module_id: module, display_name: moduleNames[module] ?? module,
        implementation_status: 'IMPLEMENTED', runtime_status: runtimeStatus,
        configured: false, worker_ready: false,
        verification_status: 'UNKNOWN', production_status: 'PENDING_LIVE_EVIDENCE',
        blocking_reason: null, required_action: null,
      }] as const);
  return <div className="page-stack layer2-page">
    <PageHeading eyebrow="LAYER 2 · OPERATOR CONSOLE" title="Tổng quan xử lý dữ liệu" description="Theo dõi implementation, cấu hình, worker readiness và workflow M01–M08 từ backend." actions={<Space><Link to="/layer2/reviews"><Button>Review queue</Button></Link><Link to="/layer2/runs"><Button type="primary">Processing runs</Button></Link></Space>} />
    <Row gutter={[16, 16]}>{[
      ['Workflow thành công', data.completed_m01_m05_runs, <ApartmentOutlined />], ['Đang xử lý', data.running_runs, <ReloadOutlined />],
      ['Asset đã xử lý', data.processed_assets, <DatabaseOutlined />], ['Workflow thất bại', data.failed_runs, <AlertOutlined />],
      ['Batch đã chuẩn hóa', data.normalized_outputs, <FileSearchOutlined />], ['Output M05', data.entity_outputs, <NodeIndexOutlined />],
    ].map(([title, value, icon]) => <Col xs={24} sm={12} lg={8} key={String(title)}><Card className="summary-card"><Space align="start"><span className="summary-icon">{icon}</span><Statistic title={title} value={value as number} /></Space></Card></Col>)}</Row>
    <Card title="Trạng thái M01–M08" extra={<Tooltip title="Trạng thái code, runtime, xác minh và production là bốn khái niệm độc lập."><SafetyCertificateOutlined /></Tooltip>}>
      <Alert type="info" showIcon title="Code đã hoàn thành không đồng nghĩa runtime hiện tại đã được cấu hình hoặc đã có bằng chứng production." style={{marginBottom: 12}} />
      <Row gutter={[12, 12]}>{statusRows.map(([module, capability]) => <Col xs={24} md={12} xl={8} key={module}><div className="module-status module-readiness"><div><Typography.Text strong>{moduleNames[module] ?? capability.display_name}</Typography.Text><Typography.Text type="secondary">{module}</Typography.Text><Space wrap><Tag color="blue">Code: Đã triển khai</Tag><Tag color={capability.configured ? 'cyan' : 'gold'}>Runtime: {capability.configured ? 'Đã cấu hình' : 'Chưa cấu hình'}</Tag><Tag color={capability.worker_ready ? 'success' : 'warning'}>{capability.worker_ready ? 'Worker sẵn sàng' : 'Worker chưa sẵn sàng'}</Tag><Tag color={capability.production_status === 'VERIFIED' ? 'success' : 'default'}>Production: {capability.production_status === 'VERIFIED' ? 'Đã xác minh' : 'Chờ bằng chứng live'}</Tag></Space>{capability.blocking_reason && <Typography.Text type="danger">{capability.blocking_reason}</Typography.Text>}{capability.required_action && <Typography.Text type="secondary">Cần: {capability.required_action}</Typography.Text>}</div><StatusTag state={capability.runtime_status} /></div></Col>)}</Row>
    </Card>
    <Card title="Cần chú ý" extra={<Link to="/layer2/runs">Mở danh sách run</Link>}>
      {data.attention.length ? <Space orientation="vertical" style={{width: '100%'}}>{data.attention.map((item, index) => <Alert key={`${String(item.kind)}-${index}`} type="warning" showIcon title={String(item.message ?? 'Cần kiểm tra')} action={item.run_id ? <Link to={`/layer2/runs/${String(item.run_id)}`}>Mở run</Link> : undefined} />)}</Space> : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Không có workflow hiện hành cần chú ý" />}
      {!!data.quarantined_assets && <Typography.Text type="secondary">Có {data.quarantined_assets} asset đã được cách ly an toàn.</Typography.Text>}
    </Card>
    <Alert type="info" showIcon title="Cách tính số liệu" description="Các chỉ số output ưu tiên attempt hiện hành đã thành công. Batch output không phải số record; số record/item chỉ hiển thị khi public contract cung cấp." />
  </div>;
}

type LineageRow = ReturnType<typeof groupRunLineages>[number];

export function Layer2RunListPage() {
  const query = useQuery({queryKey: ['layer2', 'runs'], queryFn: getLayer2Runs, refetchInterval: 5000});
  const {modal, message} = App.useApp();
  const cache = useQueryClient();
  const [showHistory, setShowHistory] = useState(false);
  const [stateFilter, setStateFilter] = useState<string>();
  const [search, setSearch] = useState('');
  const allLineages = useMemo(() => groupRunLineages(query.data?.items ?? []), [query.data]);
  const lineages = useMemo(() => allLineages.filter(({latest}) => (!stateFilter || latest.state === stateFilter) && (!search || `${latest.source_display_name ?? ''} ${latest.source_id ?? ''} ${latest.manifest_version ?? ''}`.toLowerCase().includes(search.toLowerCase()))), [allLineages, search, stateFilter]);
  const command = useMutation({
    mutationFn: ({runId, action}: {runId: string; action: ProcessAction}) => action === 'delete' ? deleteLayer2Process(runId) : controlLayer2Run(runId, 'restart'),
    onSuccess: async (_, variables) => {
      void message.success(variables.action === 'delete' ? 'Đã xóa process' : 'Đã tạo process mới chạy lại từ đầu');
      await cache.invalidateQueries({queryKey: ['layer2', 'runs']});
    },
  });
  const confirmRowAction = (run: Layer2Run, action: ProcessAction) => modal.confirm({
    title: action === 'delete' ? 'Xóa toàn bộ process này?' : 'Chạy lại process từ đầu?',
    content: action === 'delete'
      ? 'Toàn bộ attempt, step, checkpoint và lịch sử điều khiển của process sẽ bị xóa. Manifest và dữ liệu nguồn không bị xóa; bạn có thể publish lại manifest sau đó.'
      : 'Backend tự tìm attempt hiện hành, đóng nó nếu cần và tạo attempt mới với toàn bộ bước bắt đầu lại từ PENDING.',
    okText: action === 'delete' ? 'Xóa process' : 'Chạy lại process',
    okButtonProps: {danger: action === 'delete'},
    cancelText: 'Hủy',
    onOk: () => command.mutateAsync({runId: run.run_id, action}),
  });
  const attemptColumns: ColumnsType<Layer2Run> = [
    {title: 'Lần chạy', dataIndex: 'attempt_number', render: value => `Attempt ${value}`},
    {title: 'Run ID', dataIndex: 'run_id', render: value => <Space><Link to={`/layer2/runs/${value}`}>{String(value).slice(0, 12)}</Link><ShortId value={String(value)} label="run ID" /></Space>},
    {title: 'Trạng thái', dataIndex: 'state', render: (value, row) => <StatusTag state={String(value)} cancellationContext={row.cancellation_context} />},
    {title: <HelpLabel help="Số artifact batch đã commit; không phải số records.">Output một phần</HelpLabel>, dataIndex: 'partial_output_count'},
    {title: 'Replay từ', dataIndex: 'replay_of_run_id', render: value => value ? <ShortId value={String(value)} label="run gốc" /> : 'Run gốc'},
  ];
  const columns: ColumnsType<LineageRow> = [
    {title: 'Nguồn', render: (_, row) => <Space orientation="vertical" size={0}><Typography.Text strong>{row.latest.source_display_name ?? 'Không có tên nguồn'}</Typography.Text><Typography.Text type="secondary"><ShortId value={row.latest.source_id} label="source ID" /></Typography.Text></Space>},
    {title: <HelpLabel help="Manifest là bản kê khai bất biến xác định asset và version được phép xử lý.">Manifest</HelpLabel>, render: (_, row) => `v${row.latest.manifest_version ?? '—'}`},
    {title: 'Attempt hiện hành', render: (_, row) => <Link to={`/layer2/runs/${row.latest.run_id}`}>Attempt {row.latest.attempt_number}</Link>},
    {title: 'Trạng thái', render: (_, row) => row.latest.workflow_phase === 'READY_FOR_ENTITY_RESOLUTION' ? <Tag color="green">Sẵn sàng chạy M05</Tag> : <StatusTag state={row.latest.state} cancellationContext={row.latest.cancellation_context} />},
    {title: 'Assets', render: (_, row) => row.latest.asset_count},
    {title: <HelpLabel help="Số batch chuẩn hóa đã commit, không phải số record.">Đã chuẩn hóa</HelpLabel>, render: (_, row) => row.latest.normalized_outputs},
    {title: <HelpLabel help="Số batch kết quả do M05 tạo.">M05 outputs</HelpLabel>, render: (_, row) => row.latest.entity_outputs},
    {title: 'Replay', render: (_, row) => <Tag icon={<HistoryOutlined />}>{row.attempts.length} attempt</Tag>},
    {title: 'Điều khiển', render: (_, row) => <Space wrap size="small">
      <Button danger size="small" icon={<DeleteOutlined />} loading={command.isPending} onClick={() => confirmRowAction(row.latest, 'delete')}>Xóa process</Button>
      <Button size="small" type="primary" icon={<ReloadOutlined />} loading={command.isPending} onClick={() => confirmRowAction(row.latest, 'restart')}>Chạy lại process</Button>
    </Space>},
  ];
  return <div className="page-stack layer2-page">
    <PageHeading eyebrow="LAYER 2 · WORKFLOW" title="Processing runs" description="Mỗi dòng là một process của manifest. Bạn có thể chạy lại toàn bộ process hoặc xóa process để publish lại manifest." />
    <Card className="filter-panel"><div className="layer2-filter-grid"><Input.Search allowClear placeholder="Tìm nguồn hoặc manifest" value={search} onChange={event => setSearch(event.target.value)} /><Select allowClear placeholder="Tất cả trạng thái" value={stateFilter} onChange={setStateFilter} options={['PLANNED', 'RUNNING', 'PAUSE_REQUESTED', 'PAUSED', 'CANCEL_REQUESTED', 'SUCCEEDED', 'FAILED', 'CANCELLED', 'QUARANTINED'].map(value => ({value, label: value}))} /><Space><Switch checked={showHistory} onChange={setShowHistory} aria-label="Hiển thị lịch sử replay" /><span>Hiển thị lịch sử replay</span></Space></div></Card>
    {query.isError && failure(query.error)}
    <Table rowKey="rootRunId" loading={query.isLoading} dataSource={lineages} columns={columns} scroll={{x: 1050}} locale={{emptyText: <Empty description="Chưa có Layer 2 processing run phù hợp" />}} expandable={showHistory ? {expandedRowRender: row => <Table rowKey="run_id" size="small" pagination={false} columns={attemptColumns} dataSource={row.attempts} scroll={{x: 780}} />} : undefined} />
  </div>;
}

function StepDetails({steps}: {steps: Layer2Step[]}) {
  const columns: ColumnsType<Layer2Step> = [
    {title: 'Bước', dataIndex: 'operation', render: value => <OperationLabel operation={String(value)} />},
    {title: 'Module', dataIndex: 'module_owner', render: value => <Space orientation="vertical" size={0}><span>{moduleNames[String(value)] ?? value}</span><Typography.Text type="secondary">{String(value)}</Typography.Text></Space>},
    {title: 'Trạng thái', dataIndex: 'state', render: value => <StatusTag state={String(value)} />},
    {title: <HelpLabel help="Số lần worker thực sự thử chạy bước.">Lần thử</HelpLabel>, dataIndex: 'attempt'},
    {title: <HelpLabel help="Số artifact đã commit; không phải số records.">Outputs</HelpLabel>, dataIndex: 'output_count', render: (value, row) => value ? <a href={`#artifact-${row.outputs[0]?.artifact_id}`}>{value} artifact</a> : 'Chưa có'},
    {title: 'Thời gian', render: (_, row) => row.duration_seconds == null ? 'Không có dữ liệu' : `${row.duration_seconds}s`},
    {title: 'Lý do an toàn', render: (_, row) => row.safe_error_message ?? row.safe_error_code ?? 'Không có'},
  ];
  return <Table rowKey="step_run_id" size="small" pagination={false} columns={columns} dataSource={[...steps].sort((a, b) => a.pipeline_order - b.pipeline_order)} scroll={{x: 980}} />;
}

function AssetPipeline({assets, steps, loading}: {assets: Layer2Asset[]; steps: Layer2Step[]; loading: boolean}) {
  const stateFor = (asset: Layer2Asset, module: string) => asset.step_states[module];
  const columns: ColumnsType<Layer2Asset> = [
    {title: 'Asset', dataIndex: 'display_name', render: (value, row) => <Space orientation="vertical" size={0}><Typography.Text strong>{String(value)}</Typography.Text><Typography.Text type="secondary">{row.safe_provider_path}</Typography.Text></Space>},
    {title: 'Loại', dataIndex: 'data_kind', render: value => dataKindLabel(String(value))},
    {title: 'Đọc / trích xuất', render: (_, row) => <StatusTag state={stateFor(row, row.route) ?? 'PENDING'} />},
    {title: 'Chuẩn hóa', render: (_, row) => <StatusTag state={stateFor(row, 'L2-M04') ?? 'PENDING'} />},
    {title: 'Phân giải thực thể', render: (_, row) => <StatusTag state={stateFor(row, 'L2-M05') ?? 'SKIPPED'} />},
    {title: 'Ngữ nghĩa', render: (_, row) => <StatusTag state={stateFor(row, 'L2-M06') ?? 'SKIPPED'} />},
    {title: 'Chunk / embedding', render: (_, row) => <StatusTag state={stateFor(row, 'L2-M07') ?? 'SKIPPED'} />},
    {title: 'Quality / review', render: (_, row) => <StatusTag state={stateFor(row, 'L2-M08') ?? 'SKIPPED'} />},
    {title: 'Kết quả', dataIndex: 'branch_status', render: value => <StatusTag state={String(value)} />},
  ];
  return <Table rowKey="asset_id" loading={loading} columns={columns} dataSource={assets} pagination={false} scroll={{x: 1450}} expandable={{expandedRowRender: asset => <StepDetails steps={steps.filter(step => step.asset_id === asset.asset_id)} />}} locale={{emptyText: <Empty description="Run chưa có asset branch" />}} />;
}

function AssetBranches({assets, loading}: {assets: Layer2Asset[]; loading: boolean}) {
  const [selected, setSelected] = useState<Layer2Asset>();
  const columns: ColumnsType<Layer2Asset> = [
    {title: 'Asset', dataIndex: 'display_name', render: (value, row) => <Space orientation="vertical" size={0}><Typography.Text strong>{String(value)}</Typography.Text><Typography.Text type="secondary">{row.safe_provider_path}</Typography.Text></Space>},
    {title: 'Loại', dataIndex: 'data_kind', render: value => dataKindLabel(String(value))},
    {title: 'MIME type', dataIndex: 'mime_type', render: (value, row) => value ? String(value) : row.data_kind === 'MONGODB_DOCUMENTS' ? 'Không áp dụng' : 'Không có dữ liệu'},
    {title: 'Đường xử lý', dataIndex: 'route_label'},
    {title: 'Trạng thái nhánh', dataIndex: 'branch_status', render: value => <StatusTag state={String(value)} />},
    {title: 'Outputs', dataIndex: 'output_count'},
    {title: 'Thao tác', render: (_, row) => <Button onClick={() => setSelected(row)}>Chi tiết kỹ thuật</Button>},
  ];
  return <><Table rowKey="asset_id" loading={loading} columns={columns} dataSource={assets} scroll={{x: 980}} locale={{emptyText: <Empty description="Không có asset branch" />}} /><Drawer title="Chi tiết kỹ thuật asset" size="large" open={!!selected} onClose={() => setSelected(undefined)}>{selected && <Descriptions column={1} bordered items={[
    {key: 'name', label: 'Tên hiển thị', children: selected.display_name}, {key: 'asset', label: 'Asset ID', children: <ShortId value={selected.asset_id} label="asset ID" />},
    {key: 'provider', label: 'Định danh provider', children: selected.provider_asset_id}, {key: 'version', label: 'Provider version', children: <ShortId value={selected.provider_version} label="provider version" />},
    {key: 'mime', label: 'MIME', children: selected.mime_type ?? (selected.data_kind === 'MONGODB_DOCUMENTS' ? 'Không áp dụng' : 'Không có dữ liệu')},
    {key: 'checksum', label: 'Checksum', children: selected.checksum ? <ShortId value={selected.checksum} label="checksum" /> : 'Không có dữ liệu'}, {key: 'route', label: 'Route', children: selected.route_label},
  ]} />}</Drawer></>;
}

function OutputTable({outputs, loading}: {outputs: Layer2Artifact[]; loading: boolean}) {
  const [selected, setSelected] = useState<Layer2Artifact>();
  const columns: ColumnsType<Layer2Artifact> = [
    {title: 'Output', dataIndex: 'artifact_kind', render: (value, row) => <span id={`artifact-${row.artifact_id}`}>{artifactLabels[String(value)] ?? String(value)}</span>},
    {title: 'Module tạo', dataIndex: 'module_owner', render: value => `${moduleNames[String(value)] ?? value} (${value})`},
    {title: 'Asset', dataIndex: 'asset_display_name'},
    {title: 'Artifact ID', dataIndex: 'artifact_id', render: value => <ShortId value={String(value)} label="artifact ID" />},
    {title: 'Phiên bản', dataIndex: 'artifact_version', render: value => `v${value}`},
    {title: <HelpLabel help="Chỉ hiển thị khi public contract của module cung cấp con số này.">Số item</HelpLabel>, dataIndex: 'item_count', render: value => value == null ? 'Không có dữ liệu' : value},
    {title: 'Trạng thái', dataIndex: 'history_status', render: value => value === 'HISTORICAL' ? <Tag>Lịch sử</Tag> : <Tag color="success">Hiện hành</Tag>},
    {title: 'Thao tác', render: (_, row) => <Space><Button onClick={() => setSelected(row)}>Xem lineage</Button>{row.artifact_kind === 'NORMALIZATION_BATCH' && <Link to={`/layer2/m04-outputs?run=${encodeURIComponent(row.run_id)}&artifact=${encodeURIComponent(row.artifact_id)}`}><Button type="primary">Xem dữ liệu</Button></Link>}</Space>},
  ];
  return <><Table rowKey="artifact_id" loading={loading} columns={columns} dataSource={outputs} scroll={{x: 1100}} locale={{emptyText: <Empty description="Chưa có output artifact" />}} /><Drawer title="Lineage & provenance" size="large" open={!!selected} onClose={() => setSelected(undefined)}>{selected && <Space orientation="vertical" size="large" style={{width: '100%'}}><div className="lineage-flow"><span>{selected.asset_display_name}</span><span>→</span>{selected.upstream_artifact_ids.map(item => <span key={item}>{item.slice(0, 8)}</span>)}<span>→</span><strong>{artifactLabels[selected.artifact_kind] ?? selected.artifact_kind}</strong></div><Descriptions column={1} bordered items={[
    {key: 'artifact', label: 'Artifact ID', children: <ShortId value={selected.artifact_id} label="artifact ID" />}, {key: 'schema', label: 'Schema version', children: selected.schema_version},
    {key: 'checksum', label: 'Checksum SHA-256', children: <ShortId value={selected.checksum_sha256} label="checksum" />}, {key: 'module', label: 'Module sở hữu', children: selected.module_owner},
    {key: 'step', label: 'Step run ID', children: <ShortId value={selected.step_run_id} label="step run ID" />}, {key: 'manifest', label: 'Manifest', children: `v${selected.manifest_version} · ${selected.manifest_id}`},
    {key: 'items', label: 'Số item', children: selected.item_count ?? 'Không có dữ liệu'}, {key: 'created', label: 'Thời điểm tạo', children: formatDate(selected.created_at)},
  ]} /><Alert type="info" showIcon title="Nội dung an toàn" description="Projection này chỉ chứa metadata và lineage; không hiển thị record MongoDB, document body, credential hoặc secret." /></Space>}</Drawer></>;
}

function EntityResolutionPanel({steps, outputs, needsReview}: {steps: Layer2Step[]; outputs: Layer2Artifact[]; needsReview: number}) {
  const m05Steps = steps.filter(step => step.module_owner === 'L2-M05');
  const m05Outputs = outputs.filter(output => output.module_owner === 'L2-M05');
  const snapshots = m05Outputs.reduce((sum, output) => sum + (output.resolution?.snapshots.length ?? 0), 0);
  const decisions = m05Outputs.reduce((sum, output) => sum + (output.decision_summary?.decision_count ?? 0), 0);
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <Row gutter={[12, 12]}><Col xs={24} md={8}><Card><Statistic title="M05 steps thành công" value={m05Steps.filter(step => step.state === 'SUCCEEDED').length} suffix={`/ ${m05Steps.length}`} /></Card></Col><Col xs={24} md={8}><Card><Statistic title="Output batches M05" value={m05Outputs.length} /></Card></Col><Col xs={24} md={8}><Card><Statistic title="Canonical snapshots" value={snapshots} /></Card></Col></Row>
    {m05Steps.length ? <Alert type="success" showIcon title="M05 đã được thực thi" description="M05 hoàn thành ở chế độ bảo thủ. Hệ thống tạo canonical snapshot ổn định theo từng normalized input và chưa tự động merge record khi thiếu evidence." /> : <Alert type="info" showIcon title="M05 chưa chạy trong run này" />}
    <Descriptions bordered column={{xs: 1, md: 2}} items={[
      {key: 'mode', label: 'Chế độ', children: 'Conservative singleton'}, {key: 'autolink', label: 'Tự động liên kết', children: 'Đang tắt'},
      {key: 'decisions', label: 'Pair decisions', children: decisions ? `${decisions} quyết định` : 'Chưa có quyết định liên kết cặp record trong output này.'},
      {key: 'review', label: 'Cần human review', children: needsReview ? needsReview : 'Không có dữ liệu NEEDS_REVIEW'},
    ]} />
    {!!needsReview && <Alert type="warning" showIcon title="Có kết quả cần human review" description={<span>M08 sở hữu durable review workflow. <Link to="/layer2/reviews">Mở review queue</Link> để claim và quyết định theo quyền hiện tại.</span>} />}
    <OutputTable outputs={m05Outputs} loading={false} />
  </Space>;
}

export function Layer2RunDetailPage() {
  const {runId = ''} = useParams();
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('assets');
  const {modal, message} = App.useApp();
  const cache = useQueryClient();
  const run = useQuery({queryKey: ['layer2', 'runs', runId], queryFn: () => getLayer2Run(runId), refetchInterval: query => ['PLANNED', 'RUNNING', 'CANCEL_REQUESTED'].includes(query.state.data?.state ?? '') ? 2000 : false});
  const steps = useQuery({queryKey: ['layer2', 'runs', runId, 'steps'], queryFn: () => getLayer2RunSteps(runId)});
  const assets = useQuery({queryKey: ['layer2', 'runs', runId, 'assets'], queryFn: () => getLayer2RunAssets(runId)});
  const outputs = useQuery({queryKey: ['layer2', 'runs', runId, 'outputs'], queryFn: () => getLayer2RunOutputs(runId), enabled: activeTab === 'outputs' || activeTab === 'resolution'});
  const command = useMutation({mutationFn: (action: ProcessAction) => action === 'delete' ? deleteLayer2Process(runId) : controlLayer2Run(runId, 'restart'), onSuccess: (result, action) => {
    void message.success(action === 'delete' ? 'Đã xóa process' : 'Đã tạo process mới chạy lại từ đầu');
    void cache.invalidateQueries({queryKey: ['layer2', 'runs']});
    if (action === 'delete') navigate('/layer2/runs');
    else if (result && typeof result === 'object' && 'run_id' in result && typeof result.run_id === 'string') navigate(`/layer2/runs/${result.run_id}`);
  }});
  if (run.isError) return failure(run.error);
  if (!run.data) return <Card loading />;
  const data = run.data;
  const total = totalStepCount(data.step_counts);
  const terminal = terminalStepCount(data.step_counts);
  const progressStatus = data.state === 'FAILED' ? 'exception' : data.state === 'SUCCEEDED' ? 'success' : 'normal';
  const runSteps = steps.data?.items ?? [];
  const moduleSummary = ['L2-M02', 'L2-M03', 'L2-M04', 'L2-M05'].map(module => {
    const owned = runSteps.filter(step => step.module_owner === module);
    const summary = data.module_progress[module];
    return {module, total: summary?.total ?? owned.length, succeeded: summary?.succeeded ?? owned.filter(step => step.state === 'SUCCEEDED').length, outputs: owned.reduce((sum, step) => sum + step.output_count, 0)};
  });
  const confirmDelete = () => modal.confirm({title: 'Xóa toàn bộ process này?', width: 620, content: <Space orientation="vertical"><strong>Thao tác này xóa toàn bộ attempt thuộc cùng process, kể cả khi bạn đang mở một attempt lịch sử.</strong><span>Step, checkpoint, liên kết output và khóa chống publish trùng của process sẽ được dọn khỏi Layer 2.</span><span>Manifest và dữ liệu MongoDB/file nguồn không bị xóa. Sau đó bạn có thể publish lại manifest để tạo process mới.</span></Space>, okText: 'Xóa process', okButtonProps: {danger: true}, cancelText: 'Hủy', onOk: () => command.mutateAsync('delete')});
  const confirmRestart = () => modal.confirm({title: 'Chạy lại process từ đầu?', width: 620, content: <Space orientation="vertical"><span>Backend tự tìm attempt hiện hành, kể cả khi trang đang mở là attempt lịch sử.</span><span>Attempt hiện hành được đóng nếu cần, sau đó process mới bắt đầu lại toàn bộ bước từ PENDING với effect key mới.</span><span>Manifest và dữ liệu MongoDB/file nguồn không bị xóa hoặc sửa.</span></Space>, okText: 'Chạy lại process', cancelText: 'Hủy', onOk: () => command.mutateAsync('restart')});
  return <div className="page-stack layer2-page">
    <PageHeading eyebrow={`LAYER 2 · ATTEMPT ${data.attempt_number}`} title={data.source_display_name ?? `Processing run ${runId.slice(0, 12)}`} description={`Manifest v${data.manifest_version ?? '—'} · ${data.asset_count} asset · ${data.is_latest_attempt ? 'Attempt hiện hành' : 'Attempt lịch sử'}`} actions={<Space wrap>
      <Button danger icon={<DeleteOutlined />} loading={command.isPending} onClick={confirmDelete}>Xóa process</Button>
      <Button type="primary" icon={<ReloadOutlined />} loading={command.isPending} onClick={confirmRestart}>Chạy lại process</Button>
    </Space>} />
    {!data.is_latest_attempt && <Alert type="warning" showIcon title="Đây là attempt lịch sử" description={<span>Attempt hiện hành là <Link to={`/layer2/runs/${data.latest_run_id}`}>{data.latest_run_id?.slice(0, 12)}</Link>.</span>} />}
    <Alert type={data.completion_label?.toUpperCase().includes('FINAL') ? 'success' : 'info'} showIcon title={data.completion_label || 'Chưa có nhãn hoàn tất từ backend'} description="Trạng thái SUCCEEDED của processing run không tự động đồng nghĩa final publication đã PUBLISHED. Hãy kiểm tra authoritative manifest và durable receipts." action={<Link to="/layer2/publication">Mở publication</Link>} />
    <Row gutter={[16, 16]}><Col xs={24} sm={12} lg={6}><Card><Statistic title="Trạng thái" valueRender={() => <StatusTag state={data.state} cancellationContext={data.cancellation_context} />} /></Card></Col><Col xs={24} sm={12} lg={6}><Card><Statistic title="Assets" value={data.asset_count} /></Card></Col><Col xs={24} sm={12} lg={6}><Card><Statistic title="Batch chuẩn hóa" value={data.normalized_outputs} /></Card></Col><Col xs={24} sm={12} lg={6}><Card><Statistic title="Output M05" value={data.entity_outputs} /></Card></Col></Row>
    <Row gutter={[16, 16]}>{moduleSummary.filter(item => item.total > 0).map(item => <Col xs={24} sm={12} lg={6} key={item.module}><Card><Statistic title={`${item.module} bước thành công`} value={item.succeeded} suffix={`/ ${item.total}`} /><Typography.Text type="secondary">{item.outputs} artifact đã commit</Typography.Text></Card></Col>)}</Row>
    {!!data.needs_review && <Alert type="warning" showIcon title={`${data.needs_review} kết quả đang cần human review`} action={<Link to="/layer2/reviews">Mở review queue</Link>} />}
    <Card title={<HelpLabel help="Asset chỉ được tính hoàn thành khi module cuối đang bật trong phạm vi M01–M05 đã thành công; các bước SKIPPED không làm tăng tiến độ.">Tiến độ asset end-to-end</HelpLabel>}>
      <Progress percent={data.asset_count ? Math.round(data.completed_assets * 100 / data.asset_count) : 0} status={progressStatus} />
      <Typography.Text>{`Hoàn thành ${data.completed_assets}/${data.asset_count} asset · ${data.in_progress_assets} đang xử lý · ${data.failed_assets} lỗi/cách ly.`}</Typography.Text>
      <br /><Typography.Text type="secondary">{`Tiến độ kỹ thuật: ${terminal}/${total} bước đã terminal.`}</Typography.Text>
    </Card>
    <Card title="Manifest & ngữ cảnh thực thi"><Descriptions column={{xs: 1, lg: 2}} items={[
      {key: 'manifest', label: <HelpLabel help="Bản kê khai bất biến xác định chính xác asset và version Layer 2 được phép xử lý.">Manifest</HelpLabel>, children: <Space>v{data.manifest_version ?? '—'}<ShortId value={data.manifest_id} label="manifest ID" /></Space>},
      {key: 'policy', label: <HelpLabel help="Bộ quy tắc xác định module nào được bật, retry và deadline.">Workflow policy</HelpLabel>, children: `${data.policy_id ?? 'Không có dữ liệu'} / ${data.policy_version ?? '—'}`},
      {key: 'correlation', label: <HelpLabel help="Mã dùng để liên kết log và audit của cùng một luồng xử lý.">Correlation ID</HelpLabel>, children: <ShortId value={data.correlation_id} label="correlation ID" />},
      {key: 'lineage', label: <HelpLabel help="Chuỗi run gốc và các replay attempt, được giữ bất biến để audit.">Replay lineage</HelpLabel>, children: <Space><ShortId value={data.root_run_id} label="root run ID" /><Link to="/layer2/runs">Xem lịch sử replay</Link></Space>},
      {key: 'started', label: 'Bắt đầu', children: formatDate(data.started_at)}, {key: 'finished', label: 'Kết thúc', children: formatDate(data.finished_at)},
    ]} /></Card>
    <Card title="Pipeline theo asset" extra={<Typography.Text type="secondary">Mở từng asset để xem các bước theo đúng thứ tự pipeline</Typography.Text>}><AssetPipeline assets={assets.data?.items ?? []} steps={steps.data?.items ?? []} loading={assets.isLoading || steps.isLoading} /></Card>
    <Tabs activeKey={activeTab} onChange={setActiveTab} destroyOnHidden items={[
      {key: 'assets', label: 'Asset branches', children: <AssetBranches assets={assets.data?.items ?? []} loading={assets.isLoading} />},
      {key: 'outputs', label: 'Outputs & provenance', children: <OutputTable outputs={outputs.data?.items ?? []} loading={outputs.isLoading} />},
      {key: 'resolution', label: 'Entity Resolution', children: <EntityResolutionPanel steps={steps.data?.items ?? []} outputs={outputs.data?.items ?? []} needsReview={data.needs_review} />},
    ]} />
  </div>;
}

export function Layer2EntitiesPage() {
  const [includeHistory, setIncludeHistory] = useState(false);
  const query = useQuery({queryKey: ['layer2', 'entities', includeHistory], queryFn: () => getLayer2Entities(includeHistory)});
  const items = (query.data?.items ?? []) as Layer2Entity[];
  const hasCanonical = items.some(item => item.projection_kind === 'CANONICAL_ENTITY');
  const canonicalColumns: ColumnsType<Layer2Entity> = [
    {title: 'Entity ID', dataIndex: 'entity_id', render: value => <ShortId value={String(value)} label="entity ID" />},
    {title: 'Loại thực thể', dataIndex: 'entity_type'}, {title: 'Phiên bản', dataIndex: 'entity_version', render: value => `v${value}`},
    {title: 'Records liên kết', dataIndex: 'linked_record_count'}, {title: 'Nguồn', dataIndex: 'source_display_name'},
    {title: 'Asset', dataIndex: 'asset_display_name'}, {title: 'Trạng thái', dataIndex: 'history_status', render: value => value === 'CURRENT' ? <Tag color="success">Hiện hành</Tag> : <Tag>Lịch sử</Tag>},
    {title: 'Run', dataIndex: 'run_id', render: value => <Link to={`/layer2/runs/${value}`}>Mở run</Link>},
  ];
  const batchColumns: ColumnsType<Layer2Entity> = [
    {title: 'Output artifact', dataIndex: 'artifact_id', render: value => <ShortId value={String(value)} label="artifact ID" />},
    {title: 'Nguồn / asset', render: (_, row) => `${String(row.source_display_name ?? 'Không có tên nguồn')} · ${String(row.asset_display_name ?? 'Không có tên asset')}`},
    {title: 'Manifest', dataIndex: 'manifest_version', render: value => `v${String(value ?? '—')}`},
    {title: 'Chế độ', dataIndex: 'mode', render: value => value === 'CONSERVATIVE_SINGLETON' ? 'Bảo thủ / singleton' : String(value ?? 'Không có dữ liệu')},
    {title: 'Pair decisions', render: (_, row) => Number((row.decision_summary as Record<string, number> | null)?.decision_count ?? 0) ? `${Number((row.decision_summary as Record<string, number>).decision_count)} quyết định` : 'Chưa có pair decision'},
    {title: 'Trạng thái', dataIndex: 'history_status', render: value => value === 'CURRENT' ? <Tag color="success">Hiện hành</Tag> : <Tag>Lịch sử</Tag>},
    {title: 'Run', dataIndex: 'run_id', render: value => <Link to={`/layer2/runs/${value}`}>Mở run</Link>},
  ];
  return <div className="page-stack layer2-page">
    <PageHeading eyebrow="LAYER 2 · M05" title={hasCanonical ? 'Entity Explorer' : 'Kết quả xử lý M05'} description={hasCanonical ? 'Canonical entity snapshots thực sự được đọc từ public M05 output; không suy diễn từ artifact metadata.' : 'Runtime hiện có M05 batch artifacts nhưng chưa cung cấp canonical entity projection cho các output này.'} actions={<Space><Switch checked={includeHistory} onChange={setIncludeHistory} aria-label="Hiển thị output lịch sử" /><span>Output lịch sử</span></Space>} />
    {query.isError && failure(query.error)}
    {!hasCanonical && !query.isLoading && <Alert type="info" showIcon title="Đây là output batch, không phải canonical entity" description="Không có Decision = UNAVAILABLE. Khi pair decision không tồn tại, console hiển thị rõ là chưa có pair decision." />}
    <Table rowKey={row => String(row.entity_id ?? row.artifact_id)} loading={query.isLoading} dataSource={items} columns={hasCanonical ? canonicalColumns : batchColumns} scroll={{x: 1100}} locale={{emptyText: <Empty description="Chưa có output M05 hiện hành" />}} />
  </div>;
}
