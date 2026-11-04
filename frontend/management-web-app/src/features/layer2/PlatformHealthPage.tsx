import {ReloadOutlined, SafetyCertificateOutlined} from '@ant-design/icons';
import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Alert, App, Button, Card, Col, Descriptions, Row, Space, Statistic, Table, Tag, Typography} from 'antd';
import {createLayer2Backup, getLayer2PlatformHealth, getPublicationArtifacts, reconcileLayer2Publication, runLayer2RestoreDrill} from '../../api/management';

export function Layer2PlatformHealthPage() {
  const {message, modal} = App.useApp();
  const cache = useQueryClient();
  const health = useQuery({queryKey: ['layer2', 'platform-health'], queryFn: getLayer2PlatformHealth, refetchInterval: 10000});
  const artifacts = useQuery({queryKey: ['layer2', 'publication-artifacts'], queryFn: getPublicationArtifacts});
  const refresh = () => { void cache.invalidateQueries({queryKey: ['layer2']}); };
  const reconcile = useMutation({mutationFn: (dryRun: boolean) => reconcileLayer2Publication(dryRun), onSuccess: (result) => { void message.success(`Đối soát hoàn tất: ${String((result as {anomaly_count?: number}).anomaly_count ?? 0)} bất thường`); refresh(); }});
  const backup = useMutation({mutationFn: createLayer2Backup, onSuccess: () => { void message.success('Đã tạo backup manifest'); refresh(); }});
  const restore = useMutation({mutationFn: runLayer2RestoreDrill, onSuccess: () => { void message.success('Restore drill đã xác minh nội dung'); refresh(); }});
  if (health.isError) return <Alert type="error" showIcon title="Không tải được platform health" description={health.error.message} />;
  if (!health.data) return <Card loading />;
  const data = health.data;
  const latestBackup = data.latest_backup;
  const confirmReconcile = () => modal.confirm({title: 'Ghi nhận kết quả đối soát?', content: 'Thao tác chỉ ghi nhận anomaly; không xóa artifact hay object.', okText: 'Xác nhận', cancelText: 'Hủy', onOk: () => reconcile.mutate(false)});
  const confirmBackup = () => modal.confirm({title: 'Tạo backup manifest?', content: 'Manifest chỉ chứa reference và checksum an toàn.', okText: 'Xác nhận', cancelText: 'Hủy', onOk: () => backup.mutate()});
  const confirmRestore = () => latestBackup && modal.confirm({title: 'Chạy restore drill?', content: 'Hệ thống sẽ giải mã, đọc và kiểm tra checksum của các artifact trong catalog.', okText: 'Xác nhận', cancelText: 'Hủy', onOk: () => restore.mutate(String(latestBackup.backup_id))});
  return <div className="page-stack layer2-page">
    <div className="page-heading"><div><Typography.Text className="eyebrow">LAYER 2 · OPERATIONS</Typography.Text><Typography.Title level={1}>Platform health & publication</Typography.Title><Typography.Paragraph>Trạng thái cấu hình, lưu trữ mã hóa, catalog, outbox, backup và handoff an toàn.</Typography.Paragraph></div><Button icon={<ReloadOutlined />} onClick={refresh}>Làm mới</Button></div>
    {data.layer3_handoff_status !== 'READY' && <Alert type="warning" showIcon title="Final publication đang bị chặn đúng thiết kế" description={`Còn thiếu: ${data.final_publication_blockers.join(', ')}. Không có nút force publish.`} />}
    <Row gutter={[16, 16]}><Col xs={24} md={6}><Card><Statistic title="Outbox depth" value={data.outbox_depth} /></Card></Col><Col xs={24} md={6}><Card><Statistic title="Artifact cách ly" value={data.quarantined_artifacts} /></Card></Col><Col xs={24} md={6}><Card><Statistic title="Atlas live E2E" value={data.live_atlas_e2e} /></Card></Col><Col xs={24} md={6}><Card><Statistic title="Drive live E2E" value={data.live_drive_e2e} /></Card></Col></Row>
    <Card title="Readiness"><Descriptions column={{xs: 1, md: 2}} items={[
      {key: 'profile', label: 'Environment profile', children: <Tag>{data.environment_profile}</Tag>},
      {key: 'db', label: 'Database', children: data.database_readiness},
      {key: 'store', label: 'Artifact store', children: data.artifact_store_readiness},
      {key: 'encryption', label: 'Encryption', children: `${data.encryption.mode} · ${data.encryption.key_version}`},
      {key: 'index', label: 'M05 index', children: data.m05_index_status},
      {key: 'recovery', label: 'Worker recovery', children: data.worker_recovery_status},
      {key: 'contract', label: 'Contract', children: data.contract_status},
      {key: 'handoff', label: 'Layer 3 handoff', children: data.layer3_handoff_status},
      {key: 'oldest', label: 'Oldest pending publication', children: data.oldest_pending_publication ?? 'Không có'},
      {key: 'lifecycle', label: 'Artifact lifecycle counts', children: Object.entries(data.artifact_lifecycle_counts).map(([state, count]) => <Tag key={state}>{state}: {count}</Tag>)},
      {key: 'anomalies', label: 'Reconciliation anomalies', children: data.reconciliation_anomalies.length ? data.reconciliation_anomalies.join(', ') : 'Không có'},
      {key: 'backup', label: 'Backup / restore drill gần nhất', children: latestBackup ? `${String(latestBackup.state)} · ${String(latestBackup.backup_id)}` : 'Chưa có'},
    ]} /></Card>
    <Card title="Vận hành có kiểm soát"><Space wrap><Button loading={reconcile.isPending} onClick={() => reconcile.mutate(true)}>Reconciliation dry-run</Button><Button danger loading={reconcile.isPending} onClick={confirmReconcile}>Ghi nhận anomaly</Button><Button icon={<SafetyCertificateOutlined />} loading={backup.isPending} onClick={confirmBackup}>Tạo backup manifest</Button>{latestBackup && <Button loading={restore.isPending} onClick={confirmRestore}>Chạy restore drill</Button>}</Space></Card>
    <Card title="Artifact catalog"><Table rowKey={row => String(row.catalog_id)} loading={artifacts.isLoading} dataSource={artifacts.data?.items ?? []} pagination={{pageSize: 20}} columns={[{title: 'Catalog ID', dataIndex: 'catalog_id'}, {title: 'Module', dataIndex: 'producer_module'}, {title: 'Lifecycle', dataIndex: 'lifecycle_state', render: value => <Tag>{String(value)}</Tag>}, {title: 'Publication', dataIndex: 'publication_state'}, {title: 'Retention', dataIndex: 'retention_class'}]} /></Card>
  </div>;
}
