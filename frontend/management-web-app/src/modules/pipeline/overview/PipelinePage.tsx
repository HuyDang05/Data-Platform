import {useQueries, useQuery, useQueryClient} from '@tanstack/react-query';
import {useState} from 'react';
import {Link} from 'react-router-dom';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {
  buildDiagram, capabilityGroups, capabilityLabel, currentRuns, DIAGRAM, failureOf, hasBlock, IMPLEMENTATION_LABEL, kpisOf, MODULES,
  pipelineQueries, policiesInUse, PRODUCTION_LABEL, workerCode, workerLabel, type ModuleStatus, type ModuleStatuses, type PipelineStep,
} from './pipelineModel';
import './pipeline.css';

const OFF_COMMAND = 'python scripts/dev_management.py';
const EMPTY_STEPS: PipelineStep[] = [];

function CopyCommand() {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    void navigator.clipboard?.writeText(OFF_COMMAND).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1500); }, () => undefined);
  };
  return <button type="button" className="dp-btn dp-btn--sm" onClick={copy}><Icon name={copied ? 'check' : 'copy'} size={13} />{copied ? 'Đã sao chép' : 'Sao chép'}</button>;
}

/** Ingestion (M02) and extraction (M03) route codes in plain words; the code stays visible underneath. */
const ROUTE_LABEL: Record<string, string> = {
  MONGODB_ATLAS: 'MongoDB Atlas', POSTGRESQL: 'PostgreSQL', REST_OPENAPI: 'REST / OpenAPI', MCP: 'MCP',
  GOOGLE_DRIVE_PUBLISHED_PDF_TEXT: 'PDF có lớp chữ (Google Drive)', GOOGLE_DRIVE_PUBLISHED_DOCX: 'Word DOCX (Google Drive)',
  GOOGLE_DRIVE_PUBLISHED_TXT_UTF8: 'Văn bản TXT UTF-8 (Google Drive)', PDF_SCANNED_OR_IMAGE_ONLY_OCR: 'PDF scan / chỉ có ảnh (cần OCR)',
  PDF_MIXED_TEXT_AND_OCR: 'PDF lẫn chữ và ảnh', IMAGE_EXTRACTION: 'Trích xuất từ ảnh', GOOGLE_NATIVE_DOCUMENT: 'Tài liệu Google gốc (Docs/Sheets)',
  CSV: 'Tệp CSV', SHAREPOINT: 'SharePoint', S3: 'Amazon S3 / tương thích S3', UNKNOWN_BINARY: 'Tệp nhị phân không rõ loại',
};

function Card({title, label, extra, children}: {title: string; label?: string; extra?: string; children: React.ReactNode}) {
  return (
    <section className="pl-card" aria-label={label ?? title}>
      <div className="pl-card__head"><h2>{title}</h2>{extra ? <span className="pl-code">{extra}</span> : null}</div>
      {children}
    </section>
  );
}

export function PipelinePage() {
  const {session} = useSession();
  const client = useQueryClient();
  const overview = useQuery(queries.layer2Overview(session));
  const capabilities = useQuery(queries.layer2Capabilities(session));
  const runs = useQuery(pipelineQueries.runs(session));
  const current = currentRuns(runs.data?.items);
  const stepQueries = useQueries({queries: current.map(run => pipelineQueries.steps(session, run.run_id))});
  const [open, setOpen] = useState<string | null>(null);
  const [gate, setGate] = useState<string | null>(null);

  const failure = failureOf(overview.error) ?? failureOf(capabilities.error);
  const steps = stepQueries.flatMap(query => query.data?.items ?? EMPTY_STEPS);
  const stepsTruncated = stepQueries.some(query => Boolean(query.data?.next_cursor));
  const stepsLoading = stepQueries.some(query => query.isPending);
  const statuses: ModuleStatuses = capabilities.data?.module_statuses ?? {};
  const loading = overview.isPending || capabilities.isPending;
  const diagram = buildDiagram({steps, stepsTruncated, capabilities: statuses, totalRuns: overview.data?.total_runs, totalAttempts: overview.data?.total_attempts});
  const runningRun = current.find(run => run.state === 'RUNNING' || run.state === 'PLANNED');
  const kpis = overview.data ? kpisOf(overview.data, runningRun?.source_display_name ?? undefined) : [];
  const groups = capabilityGroups((capabilities.data as {modules?: unknown} | undefined)?.modules);
  const policies = policiesInUse(current);
  const attention = overview.data?.attention ?? [];
  const all = [overview, capabilities, runs, ...stepQueries];
  const updatedAt = Math.max(...all.map(query => query.dataUpdatedAt));
  const refreshing = all.some(query => query.isFetching);
  const tipGate = diagram.gates.find(item => item.id === gate);

  return (
    <div className="pl">
      <PageHeader
        overline="L5-M03 · Pipeline Operations"
        title="Tổng quan pipeline"
        description="Layer 2 — 8 module xử lý từ manifest Layer 1 tới manifest chất lượng"
        actions={<Link className="dp-btn" to="/pipeline/stages">Mở điều phối giai đoạn</Link>}
        live={<LiveIndicator updatedAt={updatedAt} refreshing={refreshing} onRefresh={() => void client.invalidateQueries({queryKey: ['pipeline']}).then(() => Promise.all([overview.refetch(), capabilities.refetch()]))} />}
      />

      {failure ? (
        <section className="pl-card pl-off">
          <NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem pipeline' : failure.kind === 'error' ? 'Không tải được pipeline' : 'Layer 2 runtime chưa bật'} code={failure.code} hint={failure.kind === 'not-configured' ? 'Management API không kết nối được với runtime Layer 2 nên sơ đồ, KPI và trạng thái module tạm thời không khả dụng.' : undefined} />
          {failure.kind === 'not-configured' ? (
            <div className="pl-off__how">
              <span className="dp-overline">Cách bật runtime Layer 2 (môi trường development)</span>
              <div className="pl-cmd"><span aria-hidden="true">$</span><code>{OFF_COMMAND}</code><CopyCommand /></div>
              <span className="pl-muted">Chạy lệnh trên ở thư mục gốc của repo, đợi Management API khởi động lại rồi bấm làm mới.</span>
            </div>
          ) : null}
        </section>
      ) : (
        <>
          <section className="pl-card pl-diagram" aria-label="Sơ đồ pipeline">
            <div className="pl-diagram__head">
              <h2>Sơ đồ pipeline · run hiện hành</h2>
              <span className="pl-legend">
                <span><span aria-hidden="true" className="pl-legend__gate" />Cổng tay (MANUAL)</span>
                <span><svg width="22" height="8" aria-hidden="true" style={{color: 'var(--color-running-fg)'}}><line x1="0" y1="4" x2="22" y2="4" stroke="currentColor" strokeWidth="2" strokeDasharray="4 3" /></svg>đang chạy</span>
              </span>
            </div>
            <div className="pl-diagram__scroll">
              <div className="pl-canvas" style={{width: DIAGRAM.width, height: DIAGRAM.height}}>
                <svg width={DIAGRAM.width} height={DIAGRAM.height} aria-hidden="true" className="pl-edges">
                  {diagram.edges.map((edge, index) => (
                    <g key={index} style={{color: edge.running ? 'var(--color-running-fg)' : edge.dim ? 'var(--color-border-strong)' : 'var(--color-text-tertiary)', opacity: edge.dim ? 0.7 : 1}}>
                      <path d={edge.d} fill="none" stroke="currentColor" strokeWidth="2" strokeDasharray={edge.running || edge.dim ? '5 3' : undefined} style={edge.running ? {animation: 'ds-dash .8s linear infinite'} : undefined} />
                      <polygon points={edge.head} fill="currentColor" />
                    </g>
                  ))}
                </svg>
                {diagram.lanes.map(lane => <span key={lane.text} className="pl-lane" style={{left: lane.x, top: lane.y}}>{lane.text}</span>)}
                {diagram.nodes.map(node => (
                  <Link key={node.id} to={node.to} aria-label={node.aria} className={`pl-node${node.running ? ' is-running' : ''}${node.dim ? ' is-dim' : ''}`} style={{left: node.x, top: node.y, width: node.w}}>
                    <span className="pl-node__title">{node.code ? <b>{node.code}</b> : null}<span>{node.name}</span></span>
                    <StatusBadge code={node.state} label={node.stateLabel} size="sm" />
                    <span className="pl-node__steps">{node.running ? <span aria-hidden="true" className="pl-pulse" /> : null}{stepsLoading && node.steps === '—' ? '…' : node.steps}</span>
                  </Link>
                ))}
                {diagram.gates.map(item => (
                  <button key={item.id} type="button" className="pl-gate" aria-label="MANUAL — mở tại Điều phối giai đoạn" style={{left: item.x - 9, top: item.y - 9}}
                    onMouseEnter={() => setGate(item.id)} onMouseLeave={() => setGate(null)} onFocus={() => setGate(item.id)} onBlur={() => setGate(null)}>
                    <span><Icon name="lock" size={9} strokeWidth={2.6} /></span>
                  </button>
                ))}
                {tipGate ? <div role="tooltip" className="pl-tip" style={{left: Math.min(DIAGRAM.width - 100, Math.max(100, tipGate.x)), top: tipGate.y - 40}}>MANUAL — mở tại Điều phối giai đoạn</div> : null}
              </div>
            </div>
            {diagram.truncated ? <p className="pl-muted pl-note">Một số run có hơn 200 bước; sơ đồ chỉ tổng hợp 200 bước đầu của mỗi run.</p> : null}
            {runs.data && current.length === 0 ? <p className="pl-muted pl-note">Chưa có run Layer 2 hiện hành — các module hiển thị trạng thái runtime.</p> : null}
          </section>

          <div className="pl-kpis">
            {loading ? Array.from({length: 6}, (_, index) => <div key={index} className="pl-kpi"><div className="dp-skeleton" style={{height: 28, width: '40%'}} /></div>) : kpis.map(kpi => (
              <div key={kpi.label} className="pl-kpi">
                <span className="pl-kpi__label">{kpi.label}</span>
                <span className="pl-kpi__value" style={{color: kpi.tone ? `var(--color-${kpi.tone}-fg)` : undefined}}>{kpi.value}</span>
                <span className="pl-muted">{kpi.sub}</span>
              </div>
            ))}
          </div>

          <div className="pl-grid">
            <Card title="Trạng thái module" label="Trạng thái module">
              <div className="pl-scroll"><div className="pl-table">
                <div className="pl-row pl-row--head"><span>Module</span><span>Triển khai</span><span>Runtime</span><span>Worker</span><span>Production</span></div>
                {MODULES.map(module => {
                  const status: ModuleStatus | undefined = statuses[module.id];
                  const block = hasBlock(status);
                  const expanded = open === module.code;
                  return (
                    <div key={module.id} className="pl-modrow">
                      <div className="pl-row" role={block ? 'button' : undefined} tabIndex={block ? 0 : undefined} aria-expanded={block ? expanded : undefined}
                        style={{cursor: block ? 'pointer' : 'default'}} onClick={block ? () => setOpen(expanded ? null : module.code) : undefined}
                        onKeyDown={block ? event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); setOpen(expanded ? null : module.code); } } : undefined}>
                        <span className="pl-mod">
                          {block ? <span className="pl-chev" style={{transform: `rotate(${expanded ? 90 : 0}deg)`}}><Icon name={'chevRight' as IconName} size={13} /></span> : <span style={{width: 14}} />}
                          <b>{module.code}</b><span>{module.name}</span>
                        </span>
                        <span><StatusBadge code={status?.implementation_status ?? 'NOT_REGISTERED'} label={IMPLEMENTATION_LABEL[status?.implementation_status ?? ''] ?? 'Chưa đăng ký'} size="sm" /></span>
                        <span><StatusBadge code={status?.runtime_status ?? 'NOT_REGISTERED'} size="sm" /></span>
                        <span><StatusBadge code={workerCode(status)} label={workerLabel(status)} size="sm" /></span>
                        <span><StatusBadge code={status?.production_status ?? 'NOT_REGISTERED'} label={PRODUCTION_LABEL[status?.production_status ?? ''] ?? status?.production_status ?? '—'} variant={status?.production_status === 'VERIFIED' ? 'success' : 'neutral'} size="sm" /></span>
                      </div>
                      {block && expanded ? (
                        <div className="pl-block">
                          <div><span className="pl-code">blocking_reason</span><span>{status?.blocking_reason ?? '—'}</span></div>
                          <div><span className="pl-code">required_action</span><span>{status?.required_action ?? '—'}</span></div>
                        </div>
                      ) : null}
                    </div>
                  );
                })}
              </div></div>
              <div className="pl-foot"><Icon name="info" size={13} /><span><code>NOT_CONFIGURED</code> nghĩa là tiến trình hiện tại thiếu profile hoặc binding, không phải thiếu code.</span></div>
            </Card>

            <aside className="pl-card" aria-label="Năng lực theo route">
              <div className="pl-card__head"><h2>Năng lực theo route</h2></div>
              {groups.length === 0 ? <p className="pl-muted pl-pad">Backend chưa công bố năng lực route.</p> : groups.map((group, index) => (
                <div key={group.code} className="pl-capgroup" style={{borderTop: index ? '1px solid var(--color-border)' : undefined}}>
                  <span className="pl-caphead"><b>{group.code}</b><span className="dp-overline">{group.title}</span></span>
                  {group.rows.map(row => (
                    <div key={row.name} className="pl-caprow"><span className="pl-capname"><b>{ROUTE_LABEL[row.name] ?? row.name.toLowerCase().replace(/_/g, ' ')}</b><code>{row.name}</code></span><StatusBadge code={row.status} label={capabilityLabel(row.status)} variant={row.status === 'IMPLEMENTED' ? 'success' : 'neutral'} size="sm" /></div>
                  ))}
                </div>
              ))}
            </aside>
          </div>

          <div className="pl-grid pl-grid--bottom">
            <Card title="Chính sách workflow đang dùng" label="Chính sách workflow">
              <div className="pl-pad">
                {policies.length === 0 ? <p className="pl-muted">Chưa có run hiện hành nào tham chiếu một chính sách workflow.</p> : policies.map(policy => (
                  <div key={`${policy.id}@${policy.version}`} className="pl-policy">
                    <span className="pl-policy__name"><code>{policy.id}</code><StatusBadge code="ACTIVE" label="Đang dùng" size="sm" /></span>
                    <div className="pl-policy__facts">
                      <div><span className="pl-muted">Phiên bản</span><b>{policy.version ?? '—'}</b></div>
                      <div><span className="pl-muted">Số run hiện hành</span><b>{policy.runs}</b></div>
                      <div><span className="pl-muted">Cổng MANUAL</span><b>{diagram.gates.length}</b><span className="pl-muted">trên sơ đồ</span></div>
                    </div>
                  </div>
                ))}
                <p className="pl-muted">Backend không công bố danh mục chính sách dự phòng; chỉ hiển thị chính sách mà run hiện hành tham chiếu.</p>
              </div>
            </Card>

            <Card title="Cần chú ý" label="Cần chú ý" extra="overview.attention">
              {attention.length === 0 && !overview.data?.quarantined_assets ? <p className="pl-muted pl-pad">Không có workflow hiện hành cần chú ý.</p> : null}
              {attention.map((item, index) => {
                const quarantine = item.kind === 'QUARANTINED_ASSET';
                const to = item.run_id ? `/pipeline/runs/${item.run_id}` : '/pipeline/runs';
                return (
                  <div key={`${item.kind}-${index}`} className="pl-attn" style={{borderTop: index ? '1px solid var(--color-border)' : undefined}}>
                    <span className={`pl-attn__icon pl-attn__icon--${quarantine ? 'warning' : 'danger'}`}><Icon name={(quarantine ? 'tri' : 'alert') as IconName} size={15} /></span>
                    <div>
                      <strong>{quarantine ? `${item.count ?? ''} asset được cách ly`.trim() : `${item.source_display_name ? `${item.source_display_name}: ` : ''}run hiện hành kết thúc do lỗi`}</strong>
                      <span className="pl-muted">{item.message ?? 'Cần kiểm tra'}</span>
                      <code>{item.kind}</code>
                    </div>
                    <Link className="dp-btn dp-btn--sm" to={to}>{quarantine ? 'Xem' : 'Xem run'}</Link>
                  </div>
                );
              })}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
