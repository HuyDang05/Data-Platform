import {LockOutlined, ReloadOutlined, SafetyCertificateOutlined} from '@ant-design/icons';
import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Alert, App, Button, Card, Col, Descriptions, Empty, Form, Input, InputNumber, Row, Select, Space, Statistic, Table, Tag, Typography} from 'antd';
import type {ColumnsType} from 'antd/es/table';
import {useRef, useState} from 'react';
import type {ReactNode} from 'react';
import {Link, useParams} from 'react-router-dom';
import {changeReviewLease, getChunkArtifacts, getQualityManifest, getQualityReport, getQualitySession, getReviewEffect, getReviewEvidence, getReviewTask, getReviewTasks, getSemanticArtifacts, ManagementApiError, reconcileQualityPublication, revokeQualityManifest, submitReviewDecision} from '../../api/management';
import {clearManagementToken, readManagementToken, storeManagementToken} from '../../api/qualityAuth';
import type {Manifest, QualitySession, ReviewTask} from './qualityModel';
import {ShortId, StatusTag} from './Layer2Ui';

function useBackendSession() {
  const [token, setToken] = useState(readManagementToken());
  const query = useQuery({queryKey: ['quality-session', token], queryFn: getQualitySession, enabled: !!token, retry: false});
  return {token, setToken, query};
}

function AccessGate({children}: {children: (session: QualitySession) => ReactNode}) {
  const {token, setToken, query} = useBackendSession();
  const [draft, setDraft] = useState('');
  if (!token || query.isError) return <Card title={<Space><LockOutlined />Kết nối backend review</Space>}>
    <Space orientation="vertical" size="middle" style={{width: '100%'}}>
      <Alert type={query.isError ? 'error' : 'info'} showIcon title={query.isError ? 'Token không được backend chấp nhận' : 'Cần trusted bearer token'} description="Token chỉ được giữ trong sessionStorage của tab này và được backend đổi thành principal/role/scope. Header vai trò do trình duyệt tự khai không được sử dụng." />
      <Input.Password aria-label="Trusted bearer token" value={draft} onChange={event => setDraft(event.target.value)} placeholder="Dán token từ secret file của môi trường local" />
      <Space><Button type="primary" disabled={!draft.trim()} onClick={() => {storeManagementToken(draft); setToken(draft.trim());}}>Xác thực</Button>{token && <Button onClick={() => {clearManagementToken(); setToken('');}}>Xóa token</Button>}</Space>
    </Space>
  </Card>;
  if (!query.data) return <Card loading />;
  return <>{children(query.data)}</>;
}

function SessionBadge({session}: {session: QualitySession}) {
  return <Space wrap><Tag icon={<SafetyCertificateOutlined />} color="blue">{session.principal_id}</Tag>{session.roles.map(role => <Tag key={role}>{role}</Tag>)}</Space>;
}

export function ReviewQueuePage() {
  return <AccessGate>{session => <ReviewQueue session={session} />}</AccessGate>;
}

function ReviewQueue({session}: {session: QualitySession}) {
  const [state, setState] = useState<string>();
  const query = useQuery({queryKey: ['review-tasks', session.organization_id], queryFn: () => getReviewTasks(session.organization_id), refetchInterval: 5000});
  const items = (query.data?.items ?? []).filter(item => !state || item.state === state);
  const columns: ColumnsType<ReviewTask> = [
    {title: 'Module', dataIndex: 'owner_module', render: value => <Tag>{String(value)}</Tag>},
    {title: 'Target', render: (_, row) => <Space orientation="vertical" size={0}><ShortId value={row.target_id} label="target ID" /><Typography.Text type="secondary">v{row.target_version} · generation {row.generation}</Typography.Text></Space>},
    {title: 'Trạng thái', dataIndex: 'state', render: value => <StatusTag state={String(value)} />},
    {title: 'Lease', render: (_, row) => row.claimant_id ? <Space orientation="vertical" size={0}><span>{row.claimant_id}</span><Typography.Text type="secondary">đến {row.lease_expires_at ? new Date(row.lease_expires_at).toLocaleString('vi-VN') : '—'}</Typography.Text></Space> : 'Chưa claim'},
    {title: 'Hạn xử lý', dataIndex: 'due_at', render: value => new Date(String(value)).toLocaleString('vi-VN')},
    {title: 'Thao tác', render: (_, row) => <Link to={`/layer2/reviews/${row.task_id}`}>Mở review</Link>},
  ];
  return <div className="page-stack layer2-page">
    <div className="page-heading"><div><Typography.Text className="eyebrow">LAYER 2 · M08</Typography.Text><Typography.Title level={1}>Hàng đợi review</Typography.Title><Typography.Paragraph>Task và lease được đọc trực tiếp từ M08. Không tự chuyển version khi có xung đột.</Typography.Paragraph></div><SessionBadge session={session} /></div>
    <Row gutter={[16, 16]}><Col xs={24} md={8}><Card><Statistic title="Tổng task" value={query.data?.items.length ?? 0} /></Card></Col><Col xs={24} md={8}><Card><Statistic title="Đang mở" value={(query.data?.items ?? []).filter(item => item.state === 'OPEN').length} /></Card></Col><Col xs={24} md={8}><Card><Statistic title="Đã claim" value={(query.data?.items ?? []).filter(item => item.state === 'CLAIMED').length} /></Card></Col></Row>
    <Card title="Bộ lọc theo quyền và trạng thái" extra={<Button icon={<ReloadOutlined spin={query.isFetching} />} onClick={() => void query.refetch()}>Làm mới</Button>}><Select allowClear aria-label="Lọc trạng thái review" placeholder="Tất cả trạng thái" value={state} onChange={setState} options={['OPEN','CLAIMED','APPROVED','EDITED','REJECTED','REWORK_REQUESTED','STALE'].map(value => ({value,label:value}))} style={{minWidth: 240}} /></Card>
    {query.isError && <Alert type="error" showIcon title="Không đọc được hàng đợi" description={query.error.message} />}
    <Table rowKey="task_id" loading={query.isLoading} columns={columns} dataSource={items} pagination={{pageSize: 20}} scroll={{x: 1000}} locale={{emptyText: <Empty description="Không có task phù hợp" />}} />
  </div>;
}

type DecisionValues = {action: 'APPROVE'|'EDIT'|'REJECT'|'REWORK'; reason_code: string; patch?: string};

function parsePatch(value: string | undefined) {
  if (!value?.trim()) return [];
  const parsed: unknown = JSON.parse(value);
  if (!Array.isArray(parsed) || parsed.length > 20 || parsed.some(item => !item || typeof item !== 'object' || Array.isArray(item))) throw new Error('Patch phải là mảng tối đa 20 operation object.');
  return parsed as Record<string, unknown>[];
}

export function ReviewTaskPage() {
  return <AccessGate>{session => <ReviewTaskDetail session={session} />}</AccessGate>;
}

function ReviewTaskDetail({session}: {session: QualitySession}) {
  const {taskId = ''} = useParams();
  const {message} = App.useApp();
  const cache = useQueryClient();
  const [outcomeId, setOutcomeId] = useState<string>();
  const [accepted, setAccepted] = useState(false);
  const idempotency = useRef(new Map<string, string>());
  const task = useQuery({queryKey: ['review-task', session.organization_id, taskId], queryFn: () => getReviewTask(session.organization_id, taskId), refetchInterval: query => ['OPEN','CLAIMED'].includes(query.state.data?.state ?? '') ? 5000 : false});
  const evidence = useQuery({queryKey: ['review-evidence', session.organization_id, taskId], queryFn: () => getReviewEvidence(session.organization_id, taskId)});
  const effect = useQuery({queryKey: ['review-effect', session.organization_id, outcomeId], queryFn: () => getReviewEffect(session.organization_id, outcomeId!), enabled: !!outcomeId, refetchInterval: query => query.state.data?.state === 'PENDING' ? 2000 : false});
  const leaseKey = `data-platform.review.lease.${taskId}`;
  const localLease = globalThis.sessionStorage?.getItem(leaseKey) ?? '';
  const lease = useMutation({mutationFn: async (operation: 'claim'|'renew'|'release') => {
    if (!task.data) throw new Error('Task chưa sẵn sàng.');
    const leaseId = operation === 'claim' ? crypto.randomUUID() : localLease;
    if (!leaseId) throw new Error('Lease của task không thuộc phiên trình duyệt này.');
    const result = await changeReviewLease(taskId, operation, {organization_id: session.organization_id, expected_task_version: task.data.version, lease_id: leaseId});
    if (operation === 'claim') globalThis.sessionStorage?.setItem(leaseKey, leaseId);
    if (operation === 'release') globalThis.sessionStorage?.removeItem(leaseKey);
    return result;
  }, onSuccess: value => {cache.setQueryData(['review-task', session.organization_id, taskId], value); void message.success('Lease đã được backend commit.');}, onError: error => {if (error instanceof ManagementApiError && error.status === 409) void task.refetch();}});
  const decision = useMutation({mutationFn: async (values: DecisionValues) => {
    if (!task.data || !localLease) throw new Error('Cần active lease của phiên này.');
    const patch = values.action === 'EDIT' ? parsePatch(values.patch) : [];
    const body = {organization_id: session.organization_id, lease_id: localLease, expected_task_version: task.data.version, expected_target_version: task.data.target_version, expected_generation: task.data.generation, input_binding_hash: task.data.target_checksum, action: values.action, reason_code: values.reason_code, patch};
    const canonical = JSON.stringify(body);
    const key = idempotency.current.get(canonical) ?? crypto.randomUUID();
    idempotency.current.set(canonical, key);
    return submitReviewDecision(taskId, key, body);
  }, onSuccess: receipt => {setAccepted(true); setOutcomeId(receipt.outcome_id); void task.refetch();}, onError: error => {if (error instanceof ManagementApiError && error.status === 409) {void message.error('Task đã thay đổi. Hãy đọc lại trước khi quyết định.'); void task.refetch();}}});
  if (task.isError) return <Alert type="error" showIcon title="Không đọc được review task" description={task.error.message} />;
  if (!task.data) return <Card loading />;
  const value = task.data;
  const canReview = session.roles.includes(value.required_role);
  const ownsLease = value.state === 'CLAIMED' && value.claimant_id === session.principal_id && !!localLease;
  return <div className="page-stack layer2-page">
    <div className="page-heading"><div><Typography.Text className="eyebrow">M08 · REVIEW DETAIL</Typography.Text><Typography.Title level={1}>Review {taskId.slice(0, 12)}</Typography.Title><Typography.Paragraph>Target/version/generation được khóa chính xác; HTTP 409 luôn yêu cầu đọc lại.</Typography.Paragraph></div><SessionBadge session={session} /></div>
    {!canReview && <Alert type="warning" showIcon title="Không có required role" description={`Task yêu cầu ${value.required_role}; các action đã được ẩn.`} />}
    {accepted && (!effect.data || effect.data.state === 'PENDING') && <Alert type="info" showIcon title="Đã nhận quyết định, đang chờ owner áp dụng" description="HTTP 202 chỉ xác nhận decision/effect đã được commit. Trang đang poll trạng thái effect." />}
    {effect.data?.state === 'APPLIED' && <Alert type="success" showIcon title="Owner effect đã APPLIED" description={<Space wrap><ShortId value={effect.data.outcome_id} label="outcome ID" />{typeof effect.data.receipt?.manifest_id === 'string' && <Link to={`/layer2/publication?manifest=${encodeURIComponent(effect.data.receipt.manifest_id)}`}>Mở final manifest</Link>}</Space>} />}
    {effect.data?.state === 'FAILED' && <Alert type="error" showIcon title="Owner effect FAILED" description={effect.data.failure_code ?? 'Không có mã lỗi'} />}
    <Card title="Binding bất biến"><Descriptions bordered column={{xs:1,lg:2}} items={[
      {key:'state',label:'Trạng thái',children:<StatusTag state={value.state} />},{key:'module',label:'Owner module',children:value.owner_module},
      {key:'target',label:'Target',children:<ShortId value={value.target_id} label="target ID" />},{key:'version',label:'Target / task version',children:`v${value.target_version} / revision ${value.version}`},
      {key:'generation',label:'Generation',children:value.generation},{key:'checksum',label:'Target checksum',children:<ShortId value={value.target_checksum} label="checksum" />},
      {key:'claimant',label:'Claimant',children:value.claimant_id ?? 'Chưa claim'},{key:'lease',label:'Lease hết hạn',children:value.lease_expires_at ? new Date(value.lease_expires_at).toLocaleString('vi-VN') : '—'},
      {key:'run',label:'Root run',children:<Link to={`/layer2/runs/${value.root_run_id}`}>Mở processing run</Link>},
    ]} /></Card>
    <Card title="Evidence preview">{evidence.data ? <Descriptions column={1} items={[{key:'redaction',label:'Chính sách redaction',children:evidence.data.redaction},{key:'preview',label:'Nội dung',children:evidence.data.preview == null ? 'Backend không cấp raw content/PII/vector cho projection này.' : String(evidence.data.preview)}]} /> : evidence.isError ? <Alert type="error" title="Không đọc được evidence" /> : <Card loading />}</Card>
    {canReview && <Card title="Lease & quyết định"><Space orientation="vertical" size="large" style={{width:'100%'}}>
      <Space wrap><Button type="primary" disabled={value.state !== 'OPEN'} loading={lease.isPending} onClick={() => lease.mutate('claim')}>Claim</Button><Button disabled={!ownsLease} onClick={() => lease.mutate('renew')}>Renew</Button><Button disabled={!ownsLease} onClick={() => lease.mutate('release')}>Release</Button></Space>
      <Form<DecisionValues> layout="vertical" onFinish={values => decision.mutate(values)} initialValues={{action:'APPROVE'}}>
        <Form.Item name="action" label="Quyết định" rules={[{required:true}]}><Select options={[{value:'APPROVE',label:'Approve'},{value:'EDIT',label:'Edit'},{value:'REJECT',label:'Reject'},{value:'REWORK',label:'Request rework'}]} /></Form.Item>
        <Form.Item name="reason_code" label="Reason code" rules={[{required:true},{max:128}]}><Input aria-label="Reason code" /></Form.Item>
        <Form.Item shouldUpdate noStyle>{({getFieldValue}) => getFieldValue('action') === 'EDIT' ? <Form.Item name="patch" label="Patch operations" help='Mảng JSON tối đa 20 operation; backend tiếp tục validate domain.' rules={[{required:true}]}><Input.TextArea aria-label="Patch operations" rows={5} /></Form.Item> : null}</Form.Item>
        <Button htmlType="submit" type="primary" disabled={!ownsLease} loading={decision.isPending}>Gửi quyết định</Button>
      </Form>
      {decision.isError && <Alert type="error" showIcon title="Quyết định chưa được nhận" description={decision.error.message} />}
    </Space></Card>}
  </div>;
}

function groupRows(manifest: Manifest) {
  return manifest.groups.map((group, index) => ({key:index, kind:String(group.kind ?? 'UNKNOWN'), required:Boolean(group.required), applicable:Boolean(group.applicable), entries:Array.isArray(group.entries) ? group.entries.length : 0}));
}

export function QualityPublicationPage() {
  return <AccessGate>{session => <QualityPublication session={session} />}</AccessGate>;
}

function QualityPublication({session}: {session: QualitySession}) {
  const initialManifest = new URLSearchParams(globalThis.location?.search ?? '').get('manifest') ?? '';
  const [manifestId, setManifestId] = useState(initialManifest);
  const [publicationKey, setPublicationKey] = useState('');
  const [generation, setGeneration] = useState(0);
  const [accepted, setAccepted] = useState<string>();
  const [revokeReason, setRevokeReason] = useState('');
  const [incidentRef, setIncidentRef] = useState('');
  const commandKeys = useRef(new Map<string, string>());
  const stableCommandKey = (payload: unknown) => {
    const canonical = JSON.stringify(payload);
    const key = commandKeys.current.get(canonical) ?? crypto.randomUUID();
    commandKeys.current.set(canonical, key);
    return key;
  };
  const manifest = useQuery({queryKey:['quality-manifest',session.organization_id,manifestId],queryFn:()=>getQualityManifest(session.organization_id,manifestId),enabled:!!manifestId,refetchInterval: query => accepted && !['PUBLISHED','REVOKED','FAILED_COMMIT'].includes(query.state.data?.lifecycle ?? '') ? 2000 : false});
  const report = useQuery({queryKey:['quality-report',session.organization_id,manifest.data?.quality_report_id],queryFn:()=>getQualityReport(session.organization_id,manifest.data!.quality_report_id),enabled:!!manifest.data?.quality_report_id});
  const reconcile = useMutation({mutationFn:()=>{const body={organization_id:session.organization_id,active_generation:generation,cancelled:false};return reconcileQualityPublication(publicationKey,stableCommandKey({publicationKey,...body}),body);},onSuccess: result=>{const id=String((result as Record<string,unknown>).manifest_id ?? '');setAccepted('reconcile');setManifestId(id);}});
  const revoke = useMutation({mutationFn:()=>{const body={organization_id:session.organization_id,expected_manifest_version:manifest.data!.version,reason_code:revokeReason,incident_ref:incidentRef};return revokeQualityManifest(manifestId,stableCommandKey({manifestId,...body}),body);},onSuccess:()=>{setAccepted('revoke');void manifest.refetch();}});
  const canReconcile = session.roles.includes('OPERATOR') && session.scopes.includes('publication:write');
  const canRevoke = session.roles.includes('DATA_STEWARD') && session.scopes.includes('publication:revoke');
  const rows = manifest.data ? groupRows(manifest.data) : [];
  return <div className="page-stack layer2-page">
    <div className="page-heading"><div><Typography.Text className="eyebrow">LAYER 2 · M08 PUBLICATION</Typography.Text><Typography.Title level={1}>Quality & final publication</Typography.Title><Typography.Paragraph>Đọc authoritative manifest, groups, omissions và durable receipts. PUBLISHED không đồng nghĩa search/index-ready.</Typography.Paragraph></div><SessionBadge session={session} /></div>
    {accepted && <Alert type={manifest.data?.lifecycle === 'PUBLISHED' || manifest.data?.lifecycle === 'REVOKED' ? 'success' : 'info'} showIcon title={manifest.data?.lifecycle === 'PUBLISHED' ? 'Manifest đã PUBLISHED' : manifest.data?.lifecycle === 'REVOKED' ? 'Manifest đã REVOKED' : 'Backend đã nhận lệnh; đang đọc lại authoritative state'} />}
    <Card title="Tra cứu manifest"><Space wrap><Input aria-label="Manifest ID" value={manifestId} onChange={event=>setManifestId(event.target.value)} placeholder="Manifest ID" style={{width:360}} /><Button onClick={()=>void manifest.refetch()} disabled={!manifestId}>Đọc manifest</Button></Space></Card>
    {manifest.isError && <Alert type="error" showIcon title="Không đọc được manifest" description={manifest.error.message} />}
    {manifest.data && <><Card title="Authoritative publication state"><Descriptions bordered column={{xs:1,lg:2}} items={[
      {key:'state',label:'Lifecycle',children:<StatusTag state={manifest.data.lifecycle} />},{key:'complete',label:'Completeness',children:manifest.data.completeness},
      {key:'run',label:'Root run',children:<Link to={`/layer2/runs/${manifest.data.root_run_id}`}>Mở run</Link>},{key:'generation',label:'Generation',children:manifest.data.generation},
      {key:'quality',label:'Quality report',children:<ShortId value={manifest.data.quality_report_id} label="quality report" />},{key:'lineage',label:'Lineage root',children:<ShortId value={manifest.data.lineage_root} label="lineage root" />},
    ]} /></Card>
    <Card title="Effective quality gate">{report.data ? <><Descriptions bordered column={{xs:1,lg:2}} items={[
      {key:'decision',label:'Gate decision',children:<StatusTag state={report.data.decision} />},{key:'state',label:'Evaluation state',children:<StatusTag state={report.data.evaluation_state} />},
      {key:'machine',label:'Machine score',children:report.data.machine_quality_score_bp == null?'Không có':`${(report.data.machine_quality_score_bp/100).toFixed(2)}%`},{key:'adjudicated',label:'Adjudicated score',children:report.data.adjudicated_quality_score_bp == null?'Không có':`${(report.data.adjudicated_quality_score_bp/100).toFixed(2)}%`},
      {key:'blocking',label:'Blocking failures',children:report.data.blocking_failures.length},{key:'reviews',label:'Unresolved reviews',children:report.data.unresolved_review_requirements.length},
      {key:'reasons',label:'Gate reasons',children:report.data.gate_reason_codes.length?report.data.gate_reason_codes.join(', '):'Không có'},
      {key:'rules',label:'Rule result set',children:<ShortId value={String(report.data.rule_results_ref.id ?? report.data.rule_results_ref.set_id ?? 'Không có')} label="rule result set" />},
    ]} /><Table size="small" pagination={false} rowKey="dimension" dataSource={Object.entries(report.data.per_dimension_scores).map(([dimension,score])=>({dimension,score}))} columns={[{title:'Dimension',dataIndex:'dimension'},{title:'Score',dataIndex:'score',render:value=>`${(Number(value)/100).toFixed(2)}%`}]} /></> : report.isError ? <Alert type="error" showIcon title="Không đọc được quality report" description={report.error.message} /> : <Card loading />}</Card>
    <Card title="Required / optional groups"><Table pagination={false} rowKey="key" dataSource={rows} columns={[{title:'Group',dataIndex:'kind'},{title:'Required',dataIndex:'required',render:value=>value?<Tag color="red">Bắt buộc</Tag>:<Tag>Tùy chọn</Tag>},{title:'Applicable',dataIndex:'applicable',render:value=>String(value)},{title:'Entries',dataIndex:'entries'}]} /></Card>
    <Row gutter={[16,16]}><Col xs={24} lg={12}><Card title="Omissions"><Table pagination={false} rowKey={(_,index)=>String(index)} dataSource={manifest.data.omissions} columns={[{title:'Group',dataIndex:'group_kind'},{title:'Reason',dataIndex:'reason_code'},{title:'Count',dataIndex:'omitted_count'}]} locale={{emptyText:<Empty description="Không có omission" />}} /></Card></Col><Col xs={24} lg={12}><Card title="Durable V3 receipts"><Table pagination={false} rowKey={(_,index)=>String(index)} dataSource={manifest.data.receipts} columns={[{title:'Artifact',dataIndex:'artifact_id'},{title:'Version',dataIndex:'artifact_version'},{title:'Environment',dataIndex:'environment_kind'}]} locale={{emptyText:<Empty description="Chưa có durable receipt" />}} /></Card></Col></Row></>}
    {canReconcile && <Card title="Reconcile publication"><Space wrap><Input aria-label="Publication key" value={publicationKey} onChange={event=>setPublicationKey(event.target.value)} placeholder="Stable publication key" style={{width:360}} /><InputNumber aria-label="Active generation" min={0} value={generation} onChange={value=>setGeneration(value ?? 0)} /><Button type="primary" loading={reconcile.isPending} disabled={!publicationKey} onClick={()=>reconcile.mutate()}>Reconcile</Button></Space>{reconcile.isError && <Alert type="error" title="Reconcile chưa được commit" description={reconcile.error.message} />}</Card>}
    {canRevoke && manifest.data?.lifecycle === 'PUBLISHED' && <Card title="Revoke published manifest"><Space wrap><Input aria-label="Revoke reason" value={revokeReason} onChange={event=>setRevokeReason(event.target.value)} placeholder="Reason code" /><Input aria-label="Incident reference" value={incidentRef} onChange={event=>setIncidentRef(event.target.value)} placeholder="Incident reference" /><Button danger loading={revoke.isPending} disabled={!revokeReason||!incidentRef} onClick={()=>revoke.mutate()}>Revoke</Button></Space></Card>}
  </div>;
}

export function SemanticChunkPage({kind}: {kind:'semantic'|'chunk'}) {
  const title = kind === 'semantic' ? 'Semantic artifacts' : 'Chunks & embeddings';
  const semantics = useQuery({queryKey:['layer2','semantics'], queryFn:getSemanticArtifacts, enabled:kind==='semantic'});
  const chunks = useQuery({queryKey:['layer2','chunks'], queryFn:getChunkArtifacts, enabled:kind==='chunk'});
  const query = kind === 'semantic' ? semantics : chunks;
  const rows = query.data?.items ?? [];
  const columns = kind === 'semantic' ? [
    {title:'Fact / relation', key:'type', render:(_:unknown,row:Record<string,unknown>)=>String(row.fact_type ?? row.relation_type ?? row.kind)},
    {title:'Statement', key:'statement', render:(_:unknown,row:Record<string,unknown>)=>`${String(row.subject)} ${String(row.predicate)} ${String(row.object)}`},
    {title:'Confidence', dataIndex:'confidence_bp', render:(value:unknown)=>`${(Number(value)/100).toFixed(2)}%`},
    {title:'Status', dataIndex:'status', render:(value:unknown)=><StatusTag state={String(value)} />},
    {title:'Evidence', key:'evidence', render:(_:unknown,row:Record<string,unknown>)=>String((row.evidence as Record<string,unknown>).redaction)},
  ] : [
    {title:'Hierarchy', dataIndex:'hierarchy_path', render:(value:unknown)=>Array.isArray(value)?value.join(' / '):''},
    {title:'Tokens', dataIndex:'token_count'}, {title:'Characters', dataIndex:'character_count'},
    {title:'Embedding', key:'embedding', render:(_:unknown,row:Record<string,unknown>)=>{const embedding=row.embedding as Record<string,unknown>;return <Space wrap><Tag color="green">{String(embedding.execution_kind)}</Tag><Tag>{String(embedding.profile)}</Tag><Tag>{String(embedding.dimension)}d</Tag></Space>;}},
    {title:'Checksum', key:'checksum', render:(_:unknown,row:Record<string,unknown>)=><ShortId value={String((row.embedding as Record<string,unknown>).checksum)} label="embedding checksum" />},
  ];
  return <div className="page-stack layer2-page"><div className="page-heading"><div><Typography.Text className="eyebrow">LAYER 2 · {kind === 'semantic' ? 'M06' : 'M07'}</Typography.Text><Typography.Title level={1}>{title}</Typography.Title><Typography.Paragraph>Dữ liệu authoritative từ owner projection; vector thô không được trả về UI.</Typography.Paragraph></div></div>{query.isError&&<Alert type="error" showIcon title="Không đọc được projection" description={query.error.message} />}<Card><Table loading={query.isLoading} rowKey={kind==='semantic'?'semantic_id':'chunk_id'} dataSource={rows as Record<string,unknown>[]} columns={columns as ColumnsType<Record<string,unknown>>} locale={{emptyText:<Empty description="Chưa có output; hãy chạy local-business journey" />}} /></Card><Space><Link to="/layer2"><Button>Xem readiness</Button></Link><Link to="/layer2/reviews"><Button type="primary">Mở review queue</Button></Link></Space></div>;
}
