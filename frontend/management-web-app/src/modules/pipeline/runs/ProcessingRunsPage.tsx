import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {useEffect, useState, type ReactNode} from 'react';
import {Link} from 'react-router-dom';
import {apiRequest, COMMAND_ROLES, isApiError, routes} from '../../../shared/api';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {failureOf} from '../overview/pipelineModel';
import {
  canCancel, canRestart, canRetry, controlReceiptSchema, deadlineText, deleteReceiptSchema, describeCommandFailure, filterLineages, groupLineages,
  moduleCode, monogram, NO_FILTER, PHASE_TONE, PHASES, policyText, processingQueries, STATE_FILTERS, stateCount, stateLabel, stepAria, stepBuckets,
  stepTotal, type Lineage, type ProcessingRun, type RunCommand, type RunFilter,
} from './processingRunsModel';
import {RunCommandDialog} from './RunCommandDialog';
import '../../../shared/styles/processingRuns.css';

type Dialog = {command: Exclude<RunCommand, 'cancel'>; lineage: Lineage} | null;
type Toast = {tone: 'ok' | 'error'; text: string} | null;

function StepBar({run}: {run: ProcessingRun}) {
  const b = stepBuckets(run.step_counts);
  const total = stepTotal(b);
  const parts: [string, number][] = [['done', b.done], ['running', b.running], ['failed', b.failed], ['pending', b.pending]];
  return (
    <div className="pr-steps">
      <span role="img" aria-label={stepAria(b)} title={stepAria(b)} className="pr-steps__bar">
        {parts.filter(([, n]) => n > 0).map(([kind, n]) => <span key={kind} className={`pr-seg pr-seg--${kind}`} style={{flex: `${n} 0 0`}} />)}
      </span>
      <span className="pr-mono-sm">{b.done}/{total} bước</span>
    </div>
  );
}

function Counts({run}: {run: ProcessingRun}) {
  return (
    <span className="pr-assets" aria-label={`${run.completed_assets} hoàn tất, ${run.failed_assets} lỗi, ${run.in_progress_assets} đang xử lý`} title="hoàn tất · lỗi · đang xử lý">
      <b className="is-ok">{run.completed_assets}</b><i> · </i><b className={run.failed_assets ? 'is-bad' : ''}>{run.failed_assets}</b><i> · </i><b className={run.in_progress_assets ? 'is-run' : ''}>{run.in_progress_assets}</b>
    </span>
  );
}

function RunCells({run, now, attemptTotal, parent}: {run: ProcessingRun; now: number; attemptTotal: number; parent: boolean}) {
  const phase = run.workflow_phase ?? 'SOURCE_PROCESSING';
  const tone = PHASE_TONE[phase] ?? 'running';
  const deadline = deadlineText(run, now);
  return (
    <>
      <div className="pr-cell-col">
        <IdChip value={run.run_id} />
        {parent ? <span className="pr-mono-sm">Attempt {run.attempt_number}/{attemptTotal}</span> : null}
      </div>
      <div><StatusBadge code={run.state} label={stateLabel(run.state)} size="sm" /></div>
      <span><span className={`pr-phase pr-phase--${tone}`} title="workflow_phase">{phase}</span></span>
      <StepBar run={run} />
      <div className="pr-mods">
        {run.current_modules.length ? run.current_modules.map(module => <span key={module} className="pr-mod"><span aria-hidden="true" className="pr-pulse" />{moduleCode(module)}</span>) : <span className="pr-dash">—</span>}
      </div>
      <Counts run={run} />
      <span className="pr-mono-md">{run.manifest_version ? `v${run.manifest_version}` : '—'}</span>
      <span className="pr-policy" title={policyText(run)}>{policyText(run)}</span>
      <span className={`pr-deadline${deadline.overdue ? ' is-overdue' : ''}`}>{deadline.text}</span>
    </>
  );
}

export function ProcessingRunsPage() {
  const {session, can} = useSession();
  const client = useQueryClient();
  const query = useQuery(processingQueries.list(session));
  const [filter, setFilter] = useState<RunFilter>(NO_FILTER);
  const [replay, setReplay] = useState(false);
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(new Set());
  const [menu, setMenu] = useState<string | null>(null);
  const [dialog, setDialog] = useState<Dialog>(null);
  const [toast, setToast] = useState<Toast>(null);
  const [highlight, setHighlight] = useState<string | null>(null);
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
  useEffect(() => {
    if (!highlight) return undefined;
    const timer = setTimeout(() => setHighlight(null), 2000);
    return () => clearTimeout(timer);
  }, [highlight]);

  const canControl = can(COMMAND_ROLES.runControl);
  const lineages = groupLineages(query.data?.items ?? []);
  const visible = filterLineages(lineages, filter);
  const failure = failureOf(query.error);
  const phaseCount = (name: string) => lineages.filter(item => (item.latest.workflow_phase ?? 'SOURCE_PROCESSING') === name).length;

  const command = useMutation({
    mutationFn: async ({kind, lineage}: {kind: RunCommand; lineage: Lineage}) => {
      const runId = lineage.latest.run_id;
      if (kind === 'delete') return apiRequest(routes.layer2RunDelete(runId), {method: 'DELETE', schema: deleteReceiptSchema, idempotent: true});
      return apiRequest(routes.layer2RunAction(runId, kind), {method: 'POST', schema: controlReceiptSchema, idempotent: true});
    },
    onSuccess: (result, {kind, lineage}) => {
      const data = result.data as {run_id?: string; deleted_attempts?: number};
      setToast({tone: 'ok', text: kind === 'delete' ? `Đã xóa lineage · ${lineage.latest.source_display_name ?? lineage.rootRunId.slice(0, 8)} (${data.deleted_attempts ?? lineage.attempts.length} attempt)` : kind === 'cancel' ? `Đã gửi lệnh hủy · run ${lineage.latest.run_id.slice(0, 4)}…` : `Đã gửi lệnh · run mới ${(data.run_id ?? '').slice(0, 4)}… · ${data.run_id ? 'QUEUED' : 'đã nhận'}`});
      if (kind === 'retry' || kind === 'restart') {
        setHighlight(lineage.rootRunId);
        setExpanded(current => new Set(current).add(lineage.rootRunId));
      }
      setDialog(null);
      void client.invalidateQueries({queryKey: ['pipeline']});
      void client.invalidateQueries({queryKey: ['layer2-overview']});
    },
    onError: error => {
      setToast({tone: 'error', text: isApiError(error) ? describeCommandFailure(error.code, error.status) : 'Không gửi được lệnh (UNKNOWN_ERROR).'});
      setDialog(null);
    },
  });

  const toggle = (root: string) => setExpanded(current => {
    const next = new Set(current);
    if (next.has(root)) next.delete(root); else next.add(root);
    return next;
  });
  const setPhase = (phase: string) => setFilter(current => ({...current, phases: current.phases.includes(phase) ? current.phases.filter(item => item !== phase) : [...current.phases, phase]}));
  const updatedAt = query.dataUpdatedAt;

  const dialogView = dialog ? (
    <RunCommandDialog command={dialog.command} runId={dialog.lineage.latest.run_id} sourceName={dialog.lineage.latest.source_display_name ?? dialog.lineage.rootRunId} assetCount={dialog.lineage.latest.asset_count} attemptCount={dialog.lineage.attempts.length} pending={command.isPending}
      onClose={() => setDialog(null)} onConfirm={() => command.mutate({kind: dialog.command, lineage: dialog.lineage})} />
  ) : null;

  const row = (lineage: Lineage, index: number): ReactNode => {
    const latest = lineage.latest;
    const attemptTotal = lineage.attempts.length;
    const open = replay || expanded.has(lineage.rootRunId);
    const older = lineage.attempts.filter(item => item.run_id !== latest.run_id).reverse();
    const name = latest.source_display_name ?? 'Không có tên nguồn';
    const menuOpen = menu === lineage.rootRunId;
    const items: {kind: RunCommand; label: string; icon: IconName; ok: boolean}[] = [
      {kind: 'cancel', label: 'Hủy', icon: 'x', ok: canCancel(latest)},
      {kind: 'retry', label: 'Retry', icon: 'refresh', ok: canRetry(latest)},
      {kind: 'restart', label: 'Restart', icon: 'play', ok: canRestart(latest)},
      {kind: 'delete', label: 'Xóa lineage', icon: 'alert', ok: true},
    ];
    const pick = (kind: RunCommand, ok: boolean) => {
      if (!ok || !canControl) return;
      setMenu(null);
      if (kind === 'cancel') command.mutate({kind, lineage});
      else setDialog({command: kind, lineage});
    };
    return (
      <div key={lineage.rootRunId} className="pr-lineage" style={{borderTop: index ? '1px solid var(--color-border)' : undefined}}>
        <div className={`pr-row pr-row--parent${highlight === lineage.rootRunId ? ' is-highlight' : ''}`}>
          <div className="pr-src">
            {attemptTotal > 1 && !replay ? (
              <button type="button" className="pr-chev" aria-expanded={open} aria-label={open ? 'Thu gọn attempt cũ' : `Mở attempt cũ (${attemptTotal - 1})`} onClick={() => toggle(lineage.rootRunId)} style={{transform: `rotate(${open ? 90 : 0}deg)`}}><Icon name={'chevRight' as IconName} size={14} /></button>
            ) : <span style={{width: 22, flex: 'none'}} />}
            <span aria-hidden="true" className="pr-mono-tile">{monogram(latest.source_display_name)}</span>
            <span className="pr-src__text">
              <span className="pr-src__name"><span>{name}</span>{replay && attemptTotal > 1 ? <span className="pr-replay">REPLAY</span> : null}</span>
              <span className="pr-mono-sm">{latest.manifest_id ? `manifest ${latest.manifest_id.slice(0, 8)}` : latest.source_id?.slice(0, 8) ?? ''}</span>
            </span>
          </div>
          <RunCells run={latest} now={now} attemptTotal={attemptTotal} parent />
          <span className="pr-menu-cell">
            <button type="button" className="pr-more" aria-label="Thao tác run" aria-haspopup="menu" aria-expanded={menuOpen} onClick={() => setMenu(menuOpen ? null : lineage.rootRunId)}><Icon name="more" size={14} /></button>
            {menuOpen ? (
              <div role="menu" className="pr-menu">
                {items.map(item => {
                  const disabled = !item.ok || !canControl;
                  return (
                    <button key={item.kind} type="button" role="menuitem" aria-disabled={disabled} className={item.kind === 'delete' ? 'is-danger' : ''} style={{opacity: disabled ? 0.45 : 1}} title={!canControl ? 'Cần role OPERATOR' : undefined} onClick={() => pick(item.kind, item.ok)}>
                      <Icon name={item.icon} size={14} />{item.label}
                    </button>
                  );
                })}
              </div>
            ) : null}
          </span>
        </div>
        {latest.state === 'SUCCEEDED' && latest.workflow_phase === 'READY_FOR_ENTITY_RESOLUTION' && latest.completion_label ? (
          <div className="pr-done"><Icon name="check" size={14} strokeWidth={2.5} /><span>{latest.completion_label}</span><Link className="dp-btn dp-btn--sm" to="/pipeline/stages">Mở cổng M05<Icon name="arrow" size={12} /></Link></div>
        ) : null}
        {open ? older.map((attempt, position) => {
          const last = position === older.length - 1;
          return (
            <div key={attempt.run_id} className="pr-row pr-row--child">
              <span aria-hidden="true" className="pr-tree" style={{height: last ? '50%' : '100%', borderBottom: last ? '1.5px solid var(--color-border-strong)' : 0}} />
              <div className="pr-src pr-src--child"><span className="pr-mono-md pr-muted">Attempt {attempt.attempt_number}/{attemptTotal}</span></div>
              <RunCells run={attempt} now={now} attemptTotal={attemptTotal} parent={false} />
              <span />
            </div>
          );
        }) : null}
      </div>
    );
  };

  return (
    <div className="pr" onClick={() => menu && setMenu(null)}>
      <PageHeader
        overline="L5-M03 · Pipeline Operations"
        title="Processing Runs"
        description="Mỗi manifest Layer 1 tạo một run; retry/restart tạo attempt mới cùng root_run_id"
        live={<LiveIndicator updatedAt={updatedAt} refreshing={query.isFetching} onRefresh={() => void query.refetch()} />}
      />

      {failure ? (
        <section className="pr-card pr-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem processing run' : failure.kind === 'error' ? 'Không tải được processing run' : 'Layer 2 runtime chưa bật'} code={failure.code} />
          {failure.kind !== 'not-configured' ? <button type="button" className="dp-btn" onClick={() => void query.refetch()}>Thử lại</button> : null}</section>
      ) : (
        <>
          <div className="pr-card pr-filters">
            <div className="pr-filters__row">
              <label className="pr-search"><Icon name="search" size={14} /><input value={filter.query} onChange={event => setFilter({...filter, query: event.target.value})} placeholder="Tên nguồn, run_id, manifest_id…" aria-label="Tìm run" /></label>
              <div role="radiogroup" aria-label="Trạng thái" className="pr-seg-ctl">
                {STATE_FILTERS.map(option => (
                  <button key={option.key} type="button" role="radio" aria-checked={filter.state === option.key} className={filter.state === option.key ? 'is-on' : ''} onClick={() => setFilter({...filter, state: option.key})}>
                    {option.label}<span>{stateCount(lineages, option.key)}</span>
                  </button>
                ))}
              </div>
              <span style={{flex: 1}} />
              <label className="pr-switch"><button type="button" role="switch" aria-checked={replay} aria-label="Hiển thị lịch sử replay" className={replay ? 'is-on' : ''} onClick={() => setReplay(!replay)}><span /></button>Hiển thị lịch sử replay</label>
            </div>
            <div className="pr-filters__row">
              <span className="dp-overline">workflow_phase</span>
              {PHASES.map(name => {
                const on = filter.phases.includes(name);
                return <button key={name} type="button" aria-pressed={on} className={`pr-pill${on ? ' is-on' : ''}`} onClick={() => setPhase(name)}>{on ? <Icon name="check" size={12} strokeWidth={2.5} /> : null}{name}<span>{phaseCount(name)}</span></button>;
              })}
              <span style={{flex: 1}} />
              <span className="pr-muted">{visible.length} lineage</span>
            </div>
          </div>

          <section className="pr-card pr-table" aria-label="Danh sách run">
            <div className="pr-scroll"><div className="pr-grid-min">
              <div className="pr-row pr-row--head"><span>Nguồn</span><span>Run</span><span>Trạng thái</span><span>Giai đoạn</span><span>Tiến độ bước</span><span>Module đang chạy</span><span title="hoàn tất · lỗi · đang xử lý">Asset</span><span>Manifest</span><span>Policy</span><span>Deadline</span><span /></div>
              {query.isPending ? Array.from({length: 4}, (_, index) => <div key={index} className="pr-row"><div className="dp-skeleton" style={{height: 20, gridColumn: '1 / -1'}} /></div>) : visible.map(row)}
              {!query.isPending && visible.length === 0 ? <div className="pr-empty">{lineages.length === 0 ? 'Chưa có processing run — publish một manifest ở Layer 1 để bắt đầu.' : 'Không có run khớp bộ lọc'}</div> : null}
            </div></div>
          </section>
        </>
      )}

      {dialogView}
      {toast ? <div role="status" className={`pr-toast${toast.tone === 'error' ? ' is-error' : ''}`}><Icon name={toast.tone === 'error' ? 'alert' : 'check'} size={14} />{toast.text}</div> : null}
    </div>
  );
}
