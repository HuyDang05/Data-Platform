import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Alert, Button, Card, Descriptions, Empty, Space, Table, Tabs, Tag, Timeline, Typography} from 'antd';
import {useCallback, useState} from 'react';
import {Link, useParams} from 'react-router-dom';
import {getCandidates, getLayer2Runs, getManifests, getRuns, getSource, processLayer2Manifest, requestRun} from '../../api/management';
import {ConnectorAssetExplorer} from './ConnectorAssetExplorer';
import {RunStatusPanel} from './RunStatusPanel';

const sensitive = /password|secret|token|private_key|service_account|content|raw_payload/i;

function flattenSafe(value: unknown, prefix = ''): Array<{key: string; value: string}> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return [];
  return Object.entries(value as Record<string, unknown>).flatMap(([key, item]) => {
    const path = prefix ? `${prefix}.${key}` : key;
    if (sensitive.test(key)) return [];
    if (/credential.*ref/i.test(key)) return [{key: path, value: `••••${String(item).slice(-4)}`}];
    if (item && typeof item === 'object' && !Array.isArray(item)) return flattenSafe(item, path);
    return [{key: path, value: Array.isArray(item) ? item.map(String).join(', ') || '—' : String(item ?? '—')}];
  });
}

function MetadataDescriptions({value}: {value: unknown}) {
  const items = flattenSafe(value);
  if (!items.length) return <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Không có metadata cấu hình khả dụng" />;
  return <Descriptions bordered size="small" column={1} items={items.map(item => ({key: item.key, label: item.key, children: item.value}))} />;
}

export function SourceDetailPage() {
  const {sourceId = ''} = useParams();
  const cache = useQueryClient();
  const [runId, setRunId] = useState<string>();
  const query = useQuery({queryKey: ['source', sourceId], queryFn: () => getSource(sourceId)});
  const runs = useQuery({queryKey: ['runs'], queryFn: getRuns});
  const candidates = useQuery({queryKey: ['candidates'], queryFn: getCandidates});
  const manifests = useQuery({queryKey: ['manifests', sourceId], queryFn: () => getManifests(sourceId)});
  const layer2Runs = useQuery({queryKey: ['layer2', 'runs'], queryFn: getLayer2Runs});
  const processManifest = useMutation({mutationFn: (manifestId: string) => processLayer2Manifest(manifestId), onSuccess: () => cache.invalidateQueries({queryKey: ['layer2', 'runs']})});
  const command = useMutation({mutationFn: (kind: 'validate' | 'discover') => requestRun(sourceId, kind), onSuccess: run => setRunId(run.run_id)});
  const finished = useCallback(() => {
    void cache.invalidateQueries({queryKey: ['source', sourceId]});
    void cache.invalidateQueries({queryKey: ['runs']});
    void cache.invalidateQueries({queryKey: ['candidates']});
    void cache.invalidateQueries({queryKey: ['manifests', sourceId]});
  }, [cache, sourceId]);
  if (query.isLoading) return <Card loading />;
  if (query.isError || !query.data) return <Alert type="error" title="Không tải được nguồn" description={query.error?.message} />;
  const source = query.data;
  const sourceRuns = (runs.data?.items ?? []).filter(item => item.source_id === sourceId);
  const sourceCandidates = (candidates.data?.items ?? []).filter(item => item.source_id === sourceId);
  const sourceLayer2Runs = (layer2Runs.data?.items ?? []).filter(item => item.source_id === sourceId);
  const assets = source.assets ?? [];
  const historyError = runs.error || candidates.error || manifests.error;
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <div className="page-heading"><div><Typography.Title level={2}>{source.display_name}</Typography.Title><Typography.Text type="secondary">{source.source_key} · {source.connector_name}</Typography.Text></div><Space><Button disabled={!source.allowed_actions.includes('VALIDATE')} onClick={() => command.mutate('validate')}>Validate</Button><Button type="primary" disabled={!source.allowed_actions.includes('DISCOVER')} onClick={() => command.mutate('discover')}>Discover</Button></Space></div>
    <Alert type="info" showIcon title="Bước tiếp theo" description={source.allowed_actions.includes('VALIDATE') ? 'Validate kết nối trước khi discovery.' : source.allowed_actions.includes('DISCOVER') ? 'Validation đã đạt; có thể chạy metadata-only discovery.' : 'Không có action hợp lệ ở trạng thái hiện tại. Xem run/candidate bên dưới.'} />
    {command.isError && <Alert type="error" title="Không bắt đầu được run" description={command.error.message} />}
    {historyError && <Alert type="warning" title="Một phần lịch sử tạm thời không khả dụng" description={historyError.message} />}
    {runId && <Card title="Tiến trình"><RunStatusPanel runId={runId} onFinished={finished} /></Card>}
    <Tabs items={[
      {key: 'overview', label: 'Tổng quan', children: <Descriptions bordered column={2}><Descriptions.Item label="Lifecycle"><Tag>{source.lifecycle}</Tag></Descriptions.Item><Descriptions.Item label="Technical owner">{source.technical_owner_id}</Descriptions.Item><Descriptions.Item label="Business owner">{source.business_owner_id || <Tag color="error">Chưa thiết lập</Tag>}</Descriptions.Item><Descriptions.Item label="Validation">{source.validation_state}</Descriptions.Item><Descriptions.Item label="Discovery">{source.discovery_state}</Descriptions.Item><Descriptions.Item label="Credential reference">{source.credential_ref ? `••••${source.credential_ref.slice(-4)}` : '—'}</Descriptions.Item><Descriptions.Item label="Cập nhật">{new Date(source.updated_at).toLocaleString('vi-VN')}</Descriptions.Item></Descriptions>},
      {key: 'configs', label: 'Cấu hình đã sanitize', children: <Space orientation="vertical" style={{width: '100%'}}>{(source.configuration_versions ?? []).map((version, index) => <Card key={index} title={`Config version ${String((version as Record<string, unknown>).version_no ?? index + 1)}`}><MetadataDescriptions value={version} /></Card>)}</Space>},
      {key: 'validation', label: 'Validation history', children: <Table rowKey="run_id" pagination={false} loading={runs.isLoading} dataSource={sourceRuns.filter(item => item.kind === 'validate')} columns={[{title: 'Run', dataIndex: 'run_id'}, {title: 'State', dataIndex: 'state', render: value => <Tag>{value}</Tag>}, {title: 'Safe result', dataIndex: 'current_step'}, {title: 'Updated', dataIndex: 'updated_at', render: value => new Date(value).toLocaleString('vi-VN')}, {title: '', render: (_, item) => <Link to={`/operations/runs/${item.run_id}`}>Chi tiết</Link>}]} />},
      {key: 'discovery', label: 'Discovery history', children: <Table rowKey="run_id" pagination={false} loading={runs.isLoading} dataSource={sourceRuns.filter(item => item.kind === 'discover')} columns={[{title: 'Run', dataIndex: 'run_id'}, {title: 'State', dataIndex: 'state', render: value => <Tag>{value}</Tag>}, {title: 'Safe result', dataIndex: 'current_step'}, {title: 'Updated', dataIndex: 'updated_at', render: value => new Date(value).toLocaleString('vi-VN')}, {title: '', render: (_, item) => <Link to={`/operations/runs/${item.run_id}`}>Chi tiết</Link>}]} />},
      {key: 'assets', label: 'Data model / Assets', children: <ConnectorAssetExplorer connectorKey={source.connector_key} assets={assets} />},
      {key: 'candidates', label: 'Candidate / Review', children: <Table rowKey="candidate_id" pagination={false} loading={candidates.isLoading} dataSource={sourceCandidates} columns={[{title: 'Candidate', dataIndex: 'candidate_id'}, {title: 'State', dataIndex: 'state', render: value => <Tag>{value}</Tag>}, {title: 'Gate', dataIndex: 'publication_gate'}, {title: '', render: (_, item) => <Link to={`/approvals/${item.candidate_id}`}>Mở review</Link>}]} />},
      {key: 'publication', label: 'Publication / Handoff', children: <Space orientation="vertical" style={{width: '100%'}}>{processManifest.isError && <Alert type="error" showIcon title="Không thể xếp hàng Layer 2" description={processManifest.error.message} />}<Table rowKey={item => String(item.manifest_id)} pagination={false} loading={manifests.isLoading} dataSource={manifests.data?.items ?? []} columns={[{title: 'Version', dataIndex: 'manifest_version'}, {title: 'Status', dataIndex: 'status', render: value => <Tag>{String(value)}</Tag>}, {title: 'Checksum', dataIndex: 'checksum', render: value => String(value).slice(0, 16)}, {title: 'Handoff', dataIndex: 'handoff_state', render: value => <Tag>{String(value ?? 'UNAVAILABLE')}</Tag>}, {title: 'Published', dataIndex: 'published_at', render: value => new Date(String(value)).toLocaleString('vi-VN')}, {title: 'Layer 2', render: (_, item) => { const run = sourceLayer2Runs.find(value => value.manifest_id === String(item.manifest_id)); return run ? <Link to={`/layer2/runs/${run.run_id}`}>Mở processing run</Link> : <Button size="small" type="primary" loading={processManifest.isPending} disabled={item.status !== 'CURRENT' || item.handoff_state !== 'ACTIVE'} onClick={() => processManifest.mutate(String(item.manifest_id))}>Xử lý bằng Layer 2</Button>; }}]} /></Space>},
      {key: 'activity', label: 'Audit / Activity', children: source.activity?.length ? <Timeline items={source.activity.map((item, index) => ({key: index, children: `${String(item.action ?? 'UNKNOWN')} · ${String(item.occurred_at ?? item.timestamp ?? '')}`}))} /> : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Chưa có audit event" />},
    ]} />
  </Space>;
}
