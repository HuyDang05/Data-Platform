import {useQuery, useQueryClient} from '@tanstack/react-query';
import {useState} from 'react';
import {Link} from 'react-router-dom';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {
  buildDiagram, capabilityGroups, capabilityLabel, currentRuns, DIAGRAM, failureOf, hasBlock, kpisOf, MODULES,
  pipelineQueries, workerCode, workerLabel, type ModuleStatus, type ModuleStatuses,
} from './overview.model';
import './overview.css';
import {humanize} from '../../../shared/labels/platformLabels';

const OFF_COMMAND = 'python src/scripts/dev_management.py';

function CopyCommand() {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    void navigator.clipboard?.writeText(OFF_COMMAND).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1500); }, () => undefined);
  };
  return <button type="button" className="dp-btn dp-btn--sm" onClick={copy}><Icon name={copied ? 'check' : 'copy'} size={13} />{copied ? 'Copied' : 'Copy'}</button>;
}

/** Ingestion (M02) and extraction (M03) route codes in plain words; the code stays visible underneath. */
const ROUTE_LABEL: Record<string, string> = {
  MONGODB_ATLAS: 'MongoDB Atlas', POSTGRESQL: 'PostgreSQL', REST_OPENAPI: 'REST / OpenAPI', MCP: 'MCP',
  GOOGLE_DRIVE_PUBLISHED_PDF_TEXT: 'PDF with text layer (Google Drive)', GOOGLE_DRIVE_PUBLISHED_DOCX: 'Word DOCX (Google Drive)',
  GOOGLE_DRIVE_PUBLISHED_TXT_UTF8: 'UTF-8 text file (Google Drive)', PDF_SCANNED_OR_IMAGE_ONLY_OCR: 'Scanned / image-only PDF (needs OCR)',
  PDF_MIXED_TEXT_AND_OCR: 'Mixed text and image PDF', IMAGE_EXTRACTION: 'Image extraction', GOOGLE_NATIVE_DOCUMENT: 'Native Google files (Docs/Sheets)',
  CSV: 'CSV file', SHAREPOINT: 'SharePoint', S3: 'Amazon S3 / S3-compatible', UNKNOWN_BINARY: 'Unknown binary file',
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
  const [open, setOpen] = useState<string | null>(null);
  const [gate, setGate] = useState<string | null>(null);

  const failure = failureOf(overview.error) ?? failureOf(capabilities.error);
  const stepsLoading = runs.isPending;
  const statuses: ModuleStatuses = capabilities.data?.module_statuses ?? {};
  const loading = overview.isPending || capabilities.isPending;
  const diagram = buildDiagram({runs: current, capabilities: statuses, totalRuns: overview.data?.total_runs, totalAttempts: overview.data?.total_attempts});
  const runningRun = current.find(run => run.state === 'RUNNING' || run.state === 'PLANNED');
  const kpis = overview.data ? kpisOf(overview.data, runningRun?.source_display_name ?? undefined) : [];
  const groups = capabilityGroups((capabilities.data as {modules?: unknown} | undefined)?.modules);
  const attention = overview.data?.attention ?? [];
  const all = [overview, capabilities, runs];
  const updatedAt = Math.max(...all.map(query => query.dataUpdatedAt));
  const refreshing = all.some(query => query.isFetching);
  const tipGate = diagram.gates.find(item => item.id === gate);

  return (
    <div className="pl">
      <PageHeader
        title="Processing Overview"
        description="Published data flowing through processing stages to the knowledge store"
        actions={<Link className="dp-btn" to="/pipeline/stages">Stage Orchestration</Link>}
        live={<LiveIndicator updatedAt={updatedAt} refreshing={refreshing} onRefresh={() => void client.invalidateQueries({queryKey: ['pipeline']}).then(() => Promise.all([overview.refetch(), capabilities.refetch()]))} />}
      />

      {failure ? (
        <section className="pl-card pl-off">
          <NotConfiguredState title={failure.kind === 'forbidden' ? 'Not authorized' : failure.kind === 'error' ? 'Could not load processing data' : 'Data processing is not enabled'} code={failure.code} />
          {failure.kind === 'not-configured' ? (
            <div className="pl-off__how">
              <span className="dp-overline">How to enable data processing (development)</span>
              <div className="pl-cmd"><span aria-hidden="true">$</span><code>{OFF_COMMAND}</code><CopyCommand /></div>
            </div>
          ) : null}
        </section>
      ) : (
        <>
          <section className="pl-card pl-diagram" aria-label="Pipeline diagram">
            <div className="pl-diagram__head">
              <h2>Processing diagram</h2>
              <span className="pl-legend">
                <span><span aria-hidden="true" className="pl-legend__gate" />Manual gate</span>
                <span><svg width="22" height="8" aria-hidden="true" style={{color: 'var(--color-running-fg)'}}><line x1="0" y1="4" x2="22" y2="4" stroke="currentColor" strokeWidth="2" strokeDasharray="4 3" /></svg>running</span>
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
                  <Link key={node.id} to={node.to} aria-label={node.aria} title={node.state === 'QUEUED' ? 'Queued for processing' : undefined} className={`pl-node${node.running ? ' is-running' : ''}${node.dim ? ' is-dim' : ''}`} style={{left: node.x, top: node.y, width: node.w}}>
                    <span className="pl-node__title"><span>{node.name}</span></span>
                    <StatusBadge code={node.state} label={node.stateLabel} size="sm" />
                    <span className="pl-node__steps">{node.running ? <span aria-hidden="true" className="pl-pulse" /> : null}{stepsLoading && node.steps === '—' ? '…' : node.steps}</span>
                  </Link>
                ))}
                {diagram.gates.map(item => (
                  <button key={item.id} type="button" className="pl-gate" aria-label="Opened manually in Stage Orchestration" style={{left: item.x - 9, top: item.y - 9}}
                    onMouseEnter={() => setGate(item.id)} onMouseLeave={() => setGate(null)} onFocus={() => setGate(item.id)} onBlur={() => setGate(null)}>
                    <span><Icon name="lock" size={9} strokeWidth={2.6} /></span>
                  </button>
                ))}
                {tipGate ? <div role="tooltip" className="pl-tip" style={{left: Math.min(DIAGRAM.width - 100, Math.max(100, tipGate.x)), top: tipGate.y - 40}}>Opened manually in Stage Orchestration</div> : null}
              </div>
            </div>
            {runs.data && current.length === 0 ? <p className="pl-muted pl-note">No processing runs yet.</p> : null}
          </section>

          <div className="pl-kpis">
            {loading ? Array.from({length: 6}, (_, index) => <div key={index} className="pl-kpi"><div className="dp-skeleton" style={{height: 28, width: '40%'}} /></div>) : kpis.map(kpi => (
              <div key={kpi.label} className="pl-kpi">
                <span className="pl-kpi__label">{kpi.label}</span>
                <span className="pl-kpi__value" style={{color: kpi.tone ? `var(--color-${kpi.tone}-fg)` : undefined}}>{kpi.value}</span>
                {kpi.sub ? <span className="pl-muted">{kpi.sub}</span> : null}
              </div>
            ))}
          </div>

          <div className="pl-grid">
            <Card title="Stage status" label="Stage status">
              <div className="pl-scroll"><div className="pl-table">
                <div className="pl-row pl-row--head"><span>Stage</span><span>Status</span><span>Worker</span></div>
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
                          <span>{module.name}</span>
                        </span>
                        <span><StatusBadge code={status?.runtime_status ?? 'NOT_REGISTERED'} size="sm" /></span>
                        <span><StatusBadge code={workerCode(status)} label={workerLabel(status)} size="sm" /></span>
                      </div>
                      {block && expanded ? (
                        <div className="pl-block">
                          <div><span className="pl-code">Reason</span><span>{humanize(status?.blocking_reason) || '—'}</span></div>
                          {status?.required_action ? <div><span className="pl-code">To do</span><span>{humanize(status.required_action)}</span></div> : null}
                        </div>
                      ) : null}
                    </div>
                  );
                })}
              </div></div>
            </Card>

            <aside className="pl-card" aria-label="Supported data kinds">
              <div className="pl-card__head"><h2>Supported data kinds</h2></div>
              {groups.length === 0 ? <p className="pl-muted pl-pad">No data.</p> : groups.map((group, index) => (
                <div key={group.code} className="pl-capgroup" style={{borderTop: index ? '1px solid var(--color-border)' : undefined}}>
                  <span className="pl-caphead"><span className="dp-overline">{group.title}</span></span>
                  {group.rows.map(row => (
                    <div key={row.name} className="pl-caprow"><span className="pl-capname"><b>{ROUTE_LABEL[row.name] ?? row.name.toLowerCase().replace(/_/g, ' ')}</b></span><StatusBadge code={row.status} label={capabilityLabel(row.status)} variant={row.status === 'IMPLEMENTED' ? 'success' : 'neutral'} size="sm" /></div>
                  ))}
                </div>
              ))}
            </aside>
          </div>

          <div className="pl-grid pl-grid--single">
            <Card title="Needs attention" label="Needs attention">
              {attention.length === 0 && !overview.data?.quarantined_assets ? <p className="pl-muted pl-pad">Nothing needs attention.</p> : null}
              {attention.map((item, index) => {
                const quarantine = item.kind === 'QUARANTINED_ASSET';
                const to = item.run_id ? `/pipeline/runs/${item.run_id}` : '/pipeline/runs';
                return (
                  <div key={`${item.kind}-${index}`} className="pl-attn" style={{borderTop: index ? '1px solid var(--color-border)' : undefined}}>
                    <span className={`pl-attn__icon pl-attn__icon--${quarantine ? 'warning' : 'danger'}`}><Icon name={(quarantine ? 'tri' : 'alert') as IconName} size={15} /></span>
                    <div>
                      <strong>{quarantine ? `${item.count ?? ''} assets quarantined`.trim() : `${item.source_display_name ? `${item.source_display_name}: ` : ''}processing run failed`}</strong>
                      <span className="pl-muted">{humanize(item.message) || 'Needs checking'}</span>
                    </div>
                    <Link className="dp-btn dp-btn--sm" to={to}>View</Link>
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
