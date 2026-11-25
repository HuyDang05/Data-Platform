import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Drawer} from 'antd';
import {useEffect, useState, type ReactNode} from 'react';
import {Link, useNavigate, useParams} from 'react-router-dom';
import {apiRequest, COMMAND_ROLES, isApiError, routes} from '../../../shared/api';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {failureOf} from '../overview/pipelineModel';
import {RunCommandDialog} from '../runs/RunCommandDialog';
import {
  canCancel, canRestart, canRetry, controlReceiptSchema, deadlineText, deleteReceiptSchema, describeCommandFailure, isLive, moduleCode, PHASE_TONE,
  policyText, stateLabel, type RunCommand,
} from '../runs/processingRunsModel';
import {
  buildGrid, buildPhases, CELL, cellOf, dagAssets, detailQueries, filterRows, finalState, FIELD_STATES, ROW_HEIGHT, topInvalidFields, VIEWPORT, windowOf,
  type GridColumn, type GridRow, type RunOutput, type RunStep,
} from './runDetailModel';
import '../../../shared/styles/processingRuns.css';
import './runDetail.css';

type TabKey = 'grid' | 'dag' | 'asset' | 'output';
type Toast = {tone: 'ok' | 'error'; text: string} | null;
const PAGE_SIZE = 12;

function Glyph({state, size = 11}: {state: string; size?: number}) {
  const glyph = cellOf(state).glyph;
  return glyph ? <Icon name={glyph as IconName} size={size} strokeWidth={2.5} /> : null;
}

function Cell({state, label, onClick, onEnter, onLeave}: {state: string; label: string; onClick: () => void; onEnter: (element: HTMLElement) => void; onLeave: () => void}) {
  return (
    <button type="button" aria-label={label} className={`rd-cell rd-cell--${cellOf(state).kind}`} onClick={onClick}
      onMouseEnter={event => onEnter(event.currentTarget)} onMouseLeave={onLeave} onFocus={event => onEnter(event.currentTarget)} onBlur={onLeave}>
      <Glyph state={state} />
    </button>
  );
}

export function RunDetailPage() {
  const {runId = ''} = useParams();
  const navigate = useNavigate();
  const {session, can} = useSession();
  const client = useQueryClient();
  const runQuery = useQuery(detailQueries.run(session, runId));
  const run = runQuery.data;
  const live = run ? isLive(run.state) : false;
  const stepsQuery = useQuery(detailQueries.steps(session, runId, live));
  const assetsQuery = useQuery(detailQueries.assets(session, runId));
  const [tab, setTab] = useState<TabKey>('grid');
  const outputsQuery = useQuery(detailQueries.outputs(session, runId, true));
  const [query, setQuery] = useState('');
  const [onlyErrors, setOnlyErrors] = useState(false);
  const [scrollTop, setScrollTop] = useState(0);
  const [page, setPage] = useState(0);
  const [openDag, setOpenDag] = useState<Record<string, boolean>>({});
  const [zoom, setZoom] = useState(1);
  const [moduleFilter, setModuleFilter] = useState('');
  const [stepId, setStepId] = useState<string | null>(null);
  const [normId, setNormId] = useState<string | null>(null);
  const normalized = useQuery(detailQueries.normalized(session, runId, normId));
  const [tip, setTip] = useState<{x: number; y: number; step: RunStep} | null>(null);
  const [menu, setMenu] = useState(false);
  const [dialog, setDialog] = useState<Exclude<RunCommand, 'cancel'> | null>(null);
  const [toast, setToast] = useState<Toast>(null);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(() => setToast(null), 3500);
    return () => clearTimeout(timer);
  }, [toast]);
  const [prevLive, setPrevLive] = useState(false);
  if (live !== prevLive) {
    setPrevLive(live);
    if (prevLive && !live && run) setToast({tone: 'ok', text: `Run đã kết thúc · ${stateLabel(run.state)}`});
  }

  const steps = stepsQuery.data?.items ?? [];
  const grid = buildGrid(steps);
  const rows = filterRows(grid.rows, query, onlyErrors);
  const view = windowOf(rows.length, scrollTop);
  const stepById = new Map(steps.map(step => [step.step_run_id, step]));
  const stepByNode = new Map(steps.map(step => [step.node_key, step]));
  const outputs = outputsQuery.data?.items ?? [];
  const assetKind = new Map((assetsQuery.data?.items ?? []).map(asset => [asset.asset_id, asset.data_kind]));
  const failure = failureOf(runQuery.error);
  const canControl = can(COMMAND_ROLES.runControl);

  const command = useMutation({
    mutationFn: async (kind: RunCommand) => {
      if (kind === 'delete') return apiRequest(routes.layer2RunDelete(runId), {method: 'DELETE', schema: deleteReceiptSchema, idempotent: true});
      return apiRequest(routes.layer2RunAction(runId, kind), {method: 'POST', schema: controlReceiptSchema, idempotent: true});
    },
    onSuccess: (result, kind) => {
      setDialog(null);
      void client.invalidateQueries({queryKey: ['pipeline']});
      if (kind === 'delete') { navigate('/pipeline/runs'); return; }
      const data = result.data as {run_id?: string};
      if (kind === 'cancel') { setToast({tone: 'ok', text: `Đã gửi lệnh hủy · run ${runId.slice(0, 4)}…`}); return; }
      setToast({tone: 'ok', text: `Đã gửi lệnh · run mới ${(data.run_id ?? '').slice(0, 4)}… · QUEUED`});
      if (data.run_id && data.run_id !== runId) navigate(`/pipeline/runs/${data.run_id}`);
    },
    onError: error => {
      setDialog(null);
      setToast({tone: 'error', text: isApiError(error) ? describeCommandFailure(error.code, error.status) : 'Không gửi được lệnh (UNKNOWN_ERROR).'});
    },
  });

  if (failure && !run) {
    return (
      <div className="rd"><h1 className="dp-sr-only">Chi tiết Processing Run</h1><section className="rd-card rd-pad">
        <NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem run' : failure.kind === 'error' ? 'Không tải được run' : 'Layer 2 runtime chưa bật'} code={failure.code} />
        <div className="rd-actions"><button type="button" className="dp-btn" onClick={() => void runQuery.refetch()}>Thử lại</button><Link className="dp-btn" to="/pipeline/runs">Về danh sách</Link></div>
      </section></div>
    );
  }
  if (!run) return <div className="rd"><h1 className="dp-sr-only">Chi tiết Processing Run</h1><div className="dp-skeleton" style={{height: 120}} /><div className="dp-skeleton" style={{height: 320}} /></div>;

  const phase = run.workflow_phase ?? 'SOURCE_PROCESSING';
  const deadline = deadlineText(run, now);
  const phases = buildPhases(run, grid.columns);
  const showTip = (step: RunStep) => (element: HTMLElement) => {
    const box = element.getBoundingClientRect();
    setTip({x: box.left + box.width / 2, y: box.top, step});
  };
  const stepOf = (row: GridRow, column: GridColumn) => row.byModule.get(column.module);
  const cellLabel = (row: GridRow, column: GridColumn, step: RunStep) => `${row.name} · ${column.id} · ${cellOf(step.state).label}`;
  const tabs: [TabKey, string, string | number][] = [['grid', 'Lưới bước', steps.length], ['dag', 'Đồ thị DAG', 'DAG'], ['asset', 'Asset', grid.rows.length], ['output', 'Output', outputs.length]];
  const meta: {k: string; v: ReactNode; sub?: string}[] = [
    {k: 'Manifest', v: <span className="rd-inline">{run.manifest_version ? `v${run.manifest_version}` : '—'}{run.manifest_id ? <IdChip value={run.manifest_id} /> : null}</span>},
    {k: 'Config version', v: run.config_version_id ? <IdChip value={run.config_version_id} /> : '—'},
    {k: 'Policy', v: <span className="rd-mono">{policyText(run)}</span>},
    {k: 'Snapshot checksum', v: run.snapshot_checksum ? <IdChip value={run.snapshot_checksum} /> : '—'},
    {k: 'Deadline', v: deadline.text, sub: live && run.deadline_at ? new Date(run.deadline_at).toLocaleString('vi-VN') : undefined},
    {k: 'Revision', v: <span className="rd-mono">{run.revision !== undefined ? `rev ${run.revision}` : '—'}</span>, sub: runQuery.dataUpdatedAt ? `cập nhật ${Math.max(0, Math.round((now - runQuery.dataUpdatedAt) / 1000))} giây trước` : undefined},
  ];
  const stepOutputs = (step: RunStep): RunOutput[] => outputs.filter(output => output.step_run_id === step.step_run_id);
  const drawerStep = stepId ? stepById.get(stepId) : undefined;
  const drawerBlocker = drawerStep?.blocked_by_step_run_id ? stepById.get(drawerStep.blocked_by_step_run_id) : undefined;

  const visibleOutputs = outputs.filter(output => !moduleFilter || output.module_owner === moduleFilter || moduleCode(output.module_owner) === moduleFilter);
  const pages = Math.max(1, Math.ceil(grid.rows.length / PAGE_SIZE));
  const pageIndex = Math.min(page, pages - 1);
  const dagRows = dagAssets(grid.rows);

  return (
    <div className="rd" onClick={() => menu && setMenu(false)}>
      <div className="rd-head">
        <div className="rd-head__text">
          <span className="dp-overline">L5-M03 · Pipeline Operations</span>
          <h1>Run · {run.source_display_name ?? run.run_id.slice(0, 12)}</h1>
          <div className="rd-ids">
            <span>run_id <IdChip value={run.run_id} /></span>
            <span>root_run_id <IdChip value={run.root_run_id} /></span>
            <span className="rd-mono">Attempt {run.attempt_number}{run.replay_of_run_id ? ` (replay của ${run.replay_of_run_id.slice(0, 4)}…)` : ''}</span>
            {run.correlation_id ? <span>correlation_id <IdChip value={run.correlation_id} /></span> : null}
          </div>
          <div className="rd-ids">
            <StatusBadge code={run.state} label={stateLabel(run.state)} size="sm" />
            <span className={`pr-phase pr-phase--${PHASE_TONE[phase] ?? 'running'}`} title="workflow_phase">{phase}</span>
            <LiveIndicator updatedAt={live ? runQuery.dataUpdatedAt : 0} paused={!live} refreshing={runQuery.isFetching} onRefresh={() => void runQuery.refetch()} />
          </div>
        </div>
        <div className="rd-head__actions">
          {canCancel(run) ? <button type="button" className="dp-btn" disabled={!canControl || command.isPending} onClick={() => command.mutate('cancel')}><Icon name="x" size={14} />Hủy</button> : null}
          <button type="button" className="dp-btn" disabled={!canRetry(run) || !canControl} onClick={() => setDialog('retry')}><Icon name="refresh" size={14} />Retry</button>
          <button type="button" className="dp-btn" disabled={!canRestart(run) || !canControl} onClick={() => setDialog('restart')}><Icon name="play" size={14} />Restart</button>
          <span className="rd-menu-wrap">
            <button type="button" className="dp-btn rd-iconbtn" aria-label="Thao tác khác" aria-haspopup="menu" aria-expanded={menu} onClick={event => { event.stopPropagation(); setMenu(!menu); }}><Icon name="more" size={14} /></button>
            {menu ? (
              <div role="menu" className="pr-menu">
                <button type="button" role="menuitem" onClick={() => { void navigator.clipboard?.writeText(JSON.stringify(run, null, 2)).then(() => setToast({tone: 'ok', text: 'Đã sao chép JSON của run'}), () => undefined); setMenu(false); }}><Icon name="copy" size={14} />Copy JSON</button>
                <button type="button" role="menuitem" className="is-danger" disabled={!canControl} onClick={() => { setMenu(false); setDialog('delete'); }}><Icon name="alert" size={14} />Xóa lineage</button>
              </div>
            ) : null}
          </span>
        </div>
      </div>

      {!run.is_latest_attempt && run.latest_run_id ? (
        <div role="note" className="pr-note pr-note--warning"><Icon name="tri" size={16} /><span>Đây là attempt lịch sử. Attempt hiện hành: <Link to={`/pipeline/runs/${run.latest_run_id}`}>{run.latest_run_id.slice(0, 12)}…</Link></span></div>
      ) : null}
      {run.state === 'SUCCEEDED' && run.workflow_phase === 'READY_FOR_ENTITY_RESOLUTION' && run.completion_label ? (
        <div role="note" className="pr-note pr-note--running"><Icon name="check" size={16} /><span>{run.completion_label}</span><Link className="dp-btn dp-btn--sm rd-push" to="/pipeline/stages">Mở cổng M05</Link></div>
      ) : null}

      <section className="rd-card rd-phases" aria-label="Giai đoạn">
        {phases.map((item, index) => (
          <div key={item.label} className={`rd-phase rd-phase--${item.state}${item.dashed ? ' is-dashed' : ''}`} style={{flex: index === phases.length - 1 ? '0 0 auto' : '1 1 0'}}>
            <span className="rd-phase__dot"><Icon name={item.icon as IconName} size={14} strokeWidth={2.5} /></span>
            <span className="rd-phase__text"><b>{item.label}</b><i>{item.sub}</i></span>
            {index < phases.length - 1 ? <span aria-hidden="true" className="rd-phase__line" /> : null}
          </div>
        ))}
      </section>

      <section className="rd-card rd-meta" aria-label="Thông tin run">
        {meta.map(item => <div key={item.k}><span className="rd-meta__k">{item.k}</span><span className="rd-meta__v">{item.v}</span>{item.sub ? <span className="rd-meta__sub">{item.sub}</span> : null}</div>)}
      </section>

      <div role="tablist" aria-label="Chi tiết run" className="rd-tabs">
        {tabs.map(([key, label, count]) => <button key={key} type="button" role="tab" aria-selected={tab === key} className={tab === key ? 'is-on' : ''} onClick={() => setTab(key)}>{label}<span>{count}</span></button>)}
      </div>

      {stepsQuery.isError ? <div role="alert" className="pr-note pr-note--warning"><Icon name="alert" size={16} /><span>Không tải được danh sách bước.</span><button type="button" className="dp-btn dp-btn--sm rd-push" onClick={() => void stepsQuery.refetch()}>Thử lại</button></div> : null}
      {stepsQuery.data?.truncated ? <div role="note" className="pr-note pr-note--warning"><Icon name="tri" size={16} /><span>Run có quá nhiều bước; chỉ hiển thị {steps.length} bước đầu.</span></div> : null}

      {tab === 'grid' ? (
        <section className="rd-card">
          <div className="rd-toolbar">
            <label className="pr-search"><Icon name="search" size={14} /><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Tìm asset theo tên…" aria-label="Tìm asset" /></label>
            <label className="pr-switch"><button type="button" role="switch" aria-checked={onlyErrors} aria-label="Chỉ bước lỗi" className={onlyErrors ? 'is-on' : ''} onClick={() => setOnlyErrors(!onlyErrors)}><span /></button>Chỉ bước lỗi</label>
            <span style={{flex: 1}} />
            <span className="pr-muted">{rows.length} / {grid.rows.length} asset · virtual scroll</span>
          </div>
          <div className="rd-legend">{Object.keys(CELL).filter(key => key !== 'CANCELLED').map(key => <span key={key}><span className={`rd-cell rd-cell--${CELL[key]!.kind} rd-cell--sm`}><Glyph state={key} size={9} /></span>{CELL[key]!.label}</span>)}</div>
          <div className="rd-gridwrap">
            <div className="rd-grid" style={{gridTemplateColumns: `minmax(240px, 1fr) repeat(${Math.max(grid.columns.length, 1)}, 132px)`}}>
              <div className="rd-grid__head"><span>Asset ↓ · Module →</span>{grid.columns.map(column => <div key={column.module}><b>{column.id}</b><span className="rd-mini" title={`${column.id} · ${column.operation}: ${column.ok}/${column.total}`}><span style={{width: `${column.total ? Math.round(column.ok / column.total * 100) : 0}%`}} /></span><i>{column.ok}/{column.total}</i></div>)}</div>
            </div>
            <div className="rd-scroll" style={{height: Math.min(VIEWPORT, Math.max(rows.length, 1) * ROW_HEIGHT)}} onScroll={event => setScrollTop(event.currentTarget.scrollTop)} data-testid="grid-scroll">
              <div style={{height: rows.length * ROW_HEIGHT, position: 'relative'}}>
                {rows.slice(view.start, view.end).map((row, offset) => (
                  <div key={row.assetId} className="rd-grid rd-grid--row" style={{top: (view.start + offset) * ROW_HEIGHT, gridTemplateColumns: `minmax(240px, 1fr) repeat(${Math.max(grid.columns.length, 1)}, 132px)`}}>
                    <span className="rd-asset"><Icon name={(assetKind.get(row.assetId) === 'FILE' || assetKind.get(row.assetId) === 'DOCUMENT' ? 'file' : 'clip') as IconName} size={13} /><span title={row.name}>{row.name}</span></span>
                    {grid.columns.map(column => {
                      const step = stepOf(row, column);
                      return <span key={column.module}>{step ? <Cell state={step.state} label={cellLabel(row, column, step)} onClick={() => { setTip(null); setStepId(step.step_run_id); }} onEnter={showTip(step)} onLeave={() => setTip(null)} /> : <span className="rd-none">—</span>}</span>;
                    })}
                  </div>
                ))}
              </div>
            </div>
            {rows.length === 0 ? <div className="pr-empty">{stepsQuery.isPending ? 'Đang tải các bước…' : 'Không có asset khớp bộ lọc'}</div> : null}
          </div>
        </section>
      ) : null}

      {tab === 'dag' ? (
        <section className="rd-card">
          <div className="rd-toolbar">
            <span className="rd-note"><code>node_key</code> · mũi tên = <code>dependency_node_keys</code> · hiển thị {dagRows.length} / {grid.rows.length} asset (ưu tiên asset lỗi hoặc đang chạy)</span>
            <span style={{flex: 1}} />
            <button type="button" className="dp-btn dp-btn--sm" aria-label="Thu nhỏ" onClick={() => setZoom(Math.max(0.5, +(zoom - 0.1).toFixed(1)))}><Icon name="minus" size={13} /></button>
            <span className="pr-mono-md">{Math.round(zoom * 100)}%</span>
            <button type="button" className="dp-btn dp-btn--sm" aria-label="Phóng to" onClick={() => setZoom(Math.min(1.4, +(zoom + 0.1).toFixed(1)))}><Icon name="plus" size={13} /></button>
            <button type="button" className="dp-btn dp-btn--sm" onClick={() => setZoom(1)}>Vừa khung</button>
          </div>
          <div className="rd-dag">
            <div className="rd-dag__canvas" style={{transform: `scale(${zoom})`}}>
              {dagRows.map((row, index) => {
                const isOpen = openDag[row.assetId] ?? index < 4;
                const nodes = grid.columns.map((column, ci) => ({column, ci, step: stepOf(row, column)})).filter(item => item.step);
                const position = new Map(nodes.map(item => [item.step!.node_key, item.ci]));
                return (
                  <div key={row.assetId} className="rd-dag__group">
                    <button type="button" className="rd-dag__toggle" aria-expanded={isOpen} onClick={() => setOpenDag({...openDag, [row.assetId]: !isOpen})}>
                      <span style={{transform: `rotate(${isOpen ? 90 : 0}deg)`}}><Icon name={'chevRight' as IconName} size={13} /></span><b>{row.name}</b>
                      <span style={{flex: 1}} />{nodes.map(item => <span key={item.column.module} className={`rd-cell rd-cell--${cellOf(item.step!.state).kind} rd-cell--sm`} title={cellOf(item.step!.state).label} />)}
                    </button>
                    {isOpen ? (
                      <div className="rd-dag__body" style={{width: 28 + grid.columns.length * 172}}>
                        <svg width={28 + grid.columns.length * 172} height={100} aria-hidden="true" className="rd-dag__edges">
                          {nodes.flatMap(item => item.step!.dependency_node_keys.map(dep => ({from: position.get(dep), to: item.ci, upstream: stepByNode.get(dep)})).filter(edge => edge.from !== undefined)).map(edge => {
                            const x1 = 28 + edge.from! * 172 + 140, x2 = 28 + edge.to * 172;
                            const tone = edge.upstream?.state === 'SUCCEEDED' ? 'var(--color-success-fg)' : edge.upstream?.state === 'FAILED' ? 'var(--color-danger-fg)' : 'var(--color-border-strong)';
                            return <g key={`${edge.from}-${edge.to}`} style={{color: tone}}><line x1={x1} y1={65} x2={x2 - 2} y2={65} stroke="currentColor" strokeWidth="2" strokeDasharray={edge.upstream?.state === 'SUCCEEDED' ? undefined : '4 3'} /><polygon points={`${x2 - 10},60 ${x2},65 ${x2 - 10},70`} fill="currentColor" /></g>;
                          })}
                        </svg>
                        {nodes.map(item => (
                          <button key={item.column.module} type="button" aria-label={`${row.name} ${item.column.id} ${cellOf(item.step!.state).label}`} className={`rd-node rd-node--${cellOf(item.step!.state).kind}`} style={{left: 28 + item.ci * 172}} onClick={() => setStepId(item.step!.step_run_id)}>
                            <span className={`rd-cell rd-cell--${cellOf(item.step!.state).kind} rd-cell--sm`}><Glyph state={item.step!.state} size={9} /></span>
                            <span><b>{item.column.id}</b><i>{cellOf(item.step!.state).label}</i></span>
                          </button>
                        ))}
                      </div>
                    ) : null}
                  </div>
                );
              })}
              {dagRows.length === 0 ? <div className="pr-empty">Chưa có bước nào để vẽ.</div> : null}
            </div>
            <div className="rd-minimap" aria-label="Minimap">{dagRows.map(row => <div key={row.assetId}>{grid.columns.map(column => { const step = stepOf(row, column); return <span key={column.module} className={step ? `rd-cell rd-cell--${cellOf(step.state).kind}` : ''} />; })}</div>)}</div>
          </div>
        </section>
      ) : null}

      {tab === 'asset' ? (
        <section className="rd-card rd-list">
          <div className="rd-list__row rd-list__row--head"><span>Tên hiển thị</span><span>Loại</span><span>Trạng thái cuối</span><span>Output</span></div>
          {grid.rows.slice(pageIndex * PAGE_SIZE, pageIndex * PAGE_SIZE + PAGE_SIZE).map(row => {
            const final = finalState(row);
            return (
              <div key={row.assetId} className="rd-list__row">
                <span className="rd-asset"><Icon name={(assetKind.get(row.assetId) === 'FILE' || assetKind.get(row.assetId) === 'DOCUMENT' ? 'file' : 'clip') as IconName} size={14} /><span>{row.name}</span></span>
                <span className="pr-mono-md">{assetKind.get(row.assetId) || '—'}</span>
                <StatusBadge code={final} label={cellOf(final).label} size="sm" />
                <span className="pr-mono-md">{[...row.byModule.values()].reduce((t, step) => t + step.output_count, 0)}</span>
              </div>
            );
          })}
          <div className="rd-list__foot"><span>Trang {pageIndex + 1}/{pages} · {grid.rows.length} asset</span><button type="button" className="dp-btn dp-btn--sm" disabled={pageIndex === 0} onClick={() => setPage(Math.max(0, pageIndex - 1))}>Trước</button><button type="button" className="dp-btn dp-btn--sm" disabled={pageIndex >= pages - 1} onClick={() => setPage(Math.min(pages - 1, pageIndex + 1))}>Sau</button></div>
        </section>
      ) : null}

      {tab === 'output' ? (
        <section className="rd-card rd-list">
          <div className="rd-toolbar">
            <span className="pr-muted">Module</span>
            <select aria-label="Lọc module" className="vr__select" value={moduleFilter} onChange={event => setModuleFilter(event.target.value)}>
              <option value="">Mọi module</option>
              {[...new Set(outputs.map(output => output.module_owner))].sort().map(owner => <option key={owner} value={owner}>{moduleCode(owner)}</option>)}
            </select>
            <span style={{flex: 1}} /><span className="pr-muted">{visibleOutputs.length} artifact</span>
          </div>
          <div className="rd-list__row rd-list__row--out rd-list__row--head"><span>Artifact kind</span><span>artifact_id</span><span>Ver</span><span>Checksum</span><span>Owner</span><span>Upstream</span><span /></div>
          {outputsQuery.isPending ? <div className="pr-empty">Đang tải output…</div> : null}
          {outputsQuery.isError ? <div className="pr-empty">Không tải được output của run.</div> : null}
          {visibleOutputs.map(output => (
            <div key={output.artifact_id} className="rd-list__row rd-list__row--out">
              <span className="pr-mono-md" style={{wordBreak: 'break-all'}}>{output.artifact_kind}</span>
              <IdChip value={output.artifact_id} />
              <span className="pr-mono-md">v{output.artifact_version}</span>
              <IdChip value={output.checksum_sha256} />
              <span className="rd-owner">{moduleCode(output.module_owner)}</span>
              <span>{output.upstream_artifact_ids[0] ? <IdChip value={output.upstream_artifact_ids[0]} /> : <span className="pr-dash">—</span>}</span>
              <span>{output.artifact_kind === 'NORMALIZATION_BATCH' ? <button type="button" className="dp-btn dp-btn--sm" onClick={() => setNormId(output.artifact_id)}><Icon name={'gauge' as IconName} size={12} />Tóm tắt chuẩn hóa</button> : null}</span>
            </div>
          ))}
          {!outputsQuery.isPending && !outputsQuery.isError && visibleOutputs.length === 0 ? <div className="pr-empty">Run chưa có artifact nào.</div> : null}
        </section>
      ) : null}

      {tip ? <div role="tooltip" className="rd-tip" style={{left: tip.x, top: tip.y - 8}}><b>{tip.step.node_key}</b><span>state <b>{tip.step.state}</b> · attempt <b>{tip.step.attempt || '—'}</b></span><span>output_count <b>{tip.step.output_count}</b></span></div> : null}

      <Drawer open={Boolean(drawerStep)} onClose={() => setStepId(null)} size={560} destroyOnHidden title={drawerStep ? <div className="rd-dtitle"><span className="rd-owner">{moduleCode(drawerStep.module_owner)}</span><div><b>{drawerStep.asset_display_name}</b><i>{drawerStep.node_key}</i></div></div> : null}>
        {drawerStep ? (
          <div className="rd-drawer" role="dialog" aria-label="Chi tiết bước">
            {drawerStep.safe_error_code ? (
              <div role="alert" className={`rd-err rd-err--${drawerStep.state === 'RETRY_WAIT' ? 'warning' : drawerStep.state === 'QUARANTINED' ? 'review' : 'danger'}`}>
                <Icon name={(drawerStep.state === 'RETRY_WAIT' ? 'history' : drawerStep.state === 'QUARANTINED' ? 'shield' : 'alert') as IconName} size={18} />
                <div><code>{drawerStep.safe_error_code}</code><span>{drawerStep.safe_error_message && drawerStep.safe_error_message !== drawerStep.safe_error_code ? drawerStep.safe_error_message : 'Backend không công bố mô tả chi tiết cho mã lỗi này.'}</span></div>
              </div>
            ) : null}
            {drawerStep.blocked_by_step_run_id ? (
              <div className="rd-blocked"><Icon name="lock" size={16} /><span>Bước này bị chặn bởi <b>{drawerBlocker ? `${moduleCode(drawerBlocker.module_owner)} · ${drawerBlocker.asset_display_name} (${cellOf(drawerBlocker.state).label})` : 'một bước khác'}</b></span>
                {drawerBlocker ? <button type="button" className="dp-btn dp-btn--sm" onClick={() => setStepId(drawerBlocker.step_run_id)}>blocked_by_step_run_id<span className="pr-mono-sm">{drawerBlocker.step_run_id.slice(0, 8)}…</span><Icon name="arrow" size={12} /></button> : null}</div>
            ) : null}
            <dl className="rd-kv">
              <div><dt>operation</dt><dd className="pr-mono-md">{drawerStep.operation || '—'}</dd></div>
              <div><dt>activation_mode</dt><dd><span className="pr-chip">{drawerStep.activation_mode}</span></dd></div>
              <div><dt>state</dt><dd><StatusBadge code={drawerStep.state} label={cellOf(drawerStep.state).label} size="sm" /></dd></div>
              <div><dt>attempt</dt><dd className="pr-mono-md">{drawerStep.attempt || '—'}</dd></div>
              <div><dt>fencing_token</dt><dd className="pr-mono-md">{drawerStep.fencing_token ?? '—'}</dd></div>
              <div><dt>checkpoint_reference_id</dt><dd>{drawerStep.checkpoint_reference_id ? <IdChip value={drawerStep.checkpoint_reference_id} /> : '—'}</dd></div>
              <div><dt>effect_receipt_id</dt><dd>{drawerStep.effect_receipt_id ? <IdChip value={drawerStep.effect_receipt_id} /> : '—'}</dd></div>
              <div><dt>output_count</dt><dd className="pr-mono-md">{drawerStep.output_count}</dd></div>
              <div><dt>dependency_node_keys</dt><dd className="pr-mono-md">[{drawerStep.dependency_node_keys.join(', ') || 'manifest'}]</dd></div>
            </dl>
            <div className="rd-outs"><b>Output ({stepOutputs(drawerStep).length})</b>
              {stepOutputs(drawerStep).map(output => <div key={output.artifact_id}><span className="pr-mono-md">{output.artifact_kind}</span><IdChip value={output.artifact_id} /></div>)}
              {stepOutputs(drawerStep).length === 0 ? <p className="pr-muted">Chưa có output cho bước này.</p> : null}
            </div>
          </div>
        ) : null}
      </Drawer>

      <Drawer open={normId !== null} onClose={() => setNormId(null)} size={640} destroyOnHidden title={<div className="rd-dtitle"><div><b>Tóm tắt chuẩn hóa</b><i>NORMALIZATION_BATCH · field theo canonical_path</i></div></div>}>
        <div className="rd-drawer" role="dialog" aria-label="Tóm tắt chuẩn hóa">
          {normalized.isPending ? <div role="status" aria-live="polite" className="rd-loading"><span><Icon name="refresh" size={16} className="dp-spin" />Đang quét toàn bộ trang của batch — có thể mất vài giây</span>{[88, 72, 94, 64, 80, 70].map(width => <div key={width} className="dp-skeleton" style={{height: 16, width: `${width}%`}} />)}</div> : null}
          {normalized.isError ? <div role="alert" className="rd-err rd-err--danger"><Icon name="alert" size={18} /><div><code>{isApiError(normalized.error) ? normalized.error.code : 'UNKNOWN_ERROR'}</code><span>Không tải được tóm tắt chuẩn hóa.</span></div></div> : null}
          {normalized.data ? (() => {
            const top = topInvalidFields(normalized.data);
            return (
              <>
                <div className="rd-norm-kpis"><div><span>Tổng output</span><b>{normalized.data.output_count.toLocaleString('vi-VN')}</b></div><div><span>Field INVALID (top 10)</span><b>{top.reduce((t, field) => t + field.invalid, 0).toLocaleString('vi-VN')}</b></div></div>
                <div className="rd-norm-legend">{FIELD_STATES.map(state => <span key={state}><span aria-hidden="true" className={`rd-state rd-state--${state}`} />{state}</span>)}</div>
                <div className="rd-outs"><b>Top 10 field có INVALID nhiều nhất</b>
                  {top.length === 0 ? <p className="pr-muted">Không có field INVALID trong batch này.</p> : null}
                  {top.map(field => (
                    <div key={field.path} className="rd-fieldrow">
                      <span title={field.path} className="pr-mono-md">{field.path}</span>
                      <span role="img" aria-label={`${field.path}: ${field.segments.map(seg => `${seg.state} ${seg.n}`).join(', ')}`} className="rd-stack">{field.segments.filter(seg => seg.n > 0).map(seg => <span key={seg.state} title={`${seg.state}: ${seg.n.toLocaleString('vi-VN')}`} className={`rd-state rd-state--${seg.state}`} style={{flex: `${seg.n} 0 0`}} />)}</span>
                      <b className="pr-mono-md">{field.invalid.toLocaleString('vi-VN')}</b>
                    </div>
                  ))}
                </div>
              </>
            );
          })() : null}
        </div>
      </Drawer>

      {dialog ? <RunCommandDialog command={dialog} runId={run.run_id} sourceName={run.source_display_name ?? run.root_run_id} assetCount={run.asset_count} attemptCount={run.attempt_number} pending={command.isPending} onClose={() => setDialog(null)} onConfirm={() => command.mutate(dialog)} /> : null}
      {toast ? <div role="status" className={`pr-toast${toast.tone === 'error' ? ' is-error' : ''}`}><Icon name={toast.tone === 'error' ? 'alert' : 'check'} size={14} />{toast.text}</div> : null}
    </div>
  );

}
