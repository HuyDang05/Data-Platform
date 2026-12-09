import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {useEffect, useState, type ReactNode} from 'react';
import {Link} from 'react-router-dom';
import {apiRequest, isApiError, routes} from '../../../shared/api';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {failureOf} from '../overview/overview.model';
import {
  canCancel, canRestart, canRetry, controlReceiptSchema, deadlineText, deleteReceiptSchema, describeCommandFailure, filterLineages, groupLineages,
  moduleCode, monogram, NO_FILTER, PHASE_TONE, PHASES, processingQueries, STATE_FILTERS, stateCount, stateLabel, stepAria, stepBuckets,
  stepTotal, type Lineage, type ProcessingRun, type RunCommand, type RunFilter,
} from './runs.model';
import {RunCommandDialog} from './RunCommandDialog';
import '../../../shared/styles/processing-runs.css';
import {useAutoDismiss} from '../../../shared/ui/useAutoDismiss';
import {Pager, usePaged} from '../../../shared/ui/Pager';
import {platformName} from '../../../shared/labels/platformLabels';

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
      <span className="pr-mono-sm">{b.done}/{total} steps</span>
    </div>
  );
}

function Counts({run}: {run: ProcessingRun}) {
  return (
    <span className="pr-assets" aria-label={`${run.completed_assets} completed, ${run.failed_assets} failed, ${run.in_progress_assets} processing`} title="completed · failed · processing">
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
        <span>{parent ? `Attempt ${run.attempt_number}${attemptTotal > 1 ? `/${attemptTotal}` : ''}` : `Attempt ${run.attempt_number}`}</span>
      </div>
      <div><StatusBadge code={run.state} label={stateLabel(run.state)} size="sm" /></div>
      <span><span className={`pr-phase pr-phase--${tone}`} title={phase}>{PHASE_NAME[phase] ?? phase}</span></span>
      <StepBar run={run} />
      <div className="pr-mods">
        {run.current_modules.length ? run.current_modules.map(module => <span key={module} className="pr-mod" title={moduleCode(module)}><span aria-hidden="true" className="pr-pulse" />{platformName(module)}</span>) : <span className="pr-dash">—</span>}
      </div>
      <Counts run={run} />
      <span className={`pr-deadline${deadline.overdue ? ' is-overdue' : ''}`}>{deadline.text}</span>
    </>
  );
}

const PHASE_NAME: Record<string, string> = {SOURCE_PROCESSING: 'Reading source', READY_FOR_ENTITY_RESOLUTION: 'Awaiting linking', ENTITY_RESOLUTION: 'Linked'};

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
  useAutoDismiss(toast, setToast, null);
  const [highlight, setHighlight] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    if (!highlight) return undefined;
    const timer = setTimeout(() => setHighlight(null), 2000);
    return () => clearTimeout(timer);
  }, [highlight]);

  const canControl = can('runControl');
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
      setToast({tone: 'ok', text: kind === 'delete' ? `Lineage deleted · ${lineage.latest.source_display_name ?? lineage.rootRunId.slice(0, 8)} (${data.deleted_attempts ?? lineage.attempts.length} attempts)` : kind === 'cancel' ? `Cancel requested · run ${lineage.latest.run_id.slice(0, 4)}…` : `Command sent · new run ${(data.run_id ?? '').slice(0, 4)}… · ${data.run_id ? 'QUEUED' : 'accepted'}`});
      if (kind === 'retry' || kind === 'restart') {
        setHighlight(lineage.rootRunId);
        setExpanded(current => new Set(current).add(lineage.rootRunId));
      }
      setDialog(null);
      void client.invalidateQueries({queryKey: ['pipeline']});
      void client.invalidateQueries({queryKey: ['layer2-overview']});
    },
    onError: error => {
      setToast({tone: 'error', text: isApiError(error) ? describeCommandFailure(error.code, error.status) : 'Could not send the command (UNKNOWN_ERROR).'});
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
    const name = latest.source_display_name ?? 'Unnamed source';
    const menuOpen = menu === lineage.rootRunId;
    const items: {kind: RunCommand; label: string; icon: IconName; ok: boolean}[] = [
      {kind: 'cancel', label: 'Cancel', icon: 'x', ok: canCancel(latest)},
      {kind: 'retry', label: 'Retry', icon: 'refresh', ok: canRetry(latest)},
      {kind: 'restart', label: 'Restart from scratch', icon: 'play', ok: canRestart(latest)},
      {kind: 'delete', label: 'Delete lineage', icon: 'alert', ok: true},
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
              <button type="button" className="pr-chev" aria-expanded={open} aria-label={open ? 'Hide earlier attempts' : `Show earlier attempts (${attemptTotal - 1})`} onClick={() => toggle(lineage.rootRunId)} style={{transform: `rotate(${open ? 90 : 0}deg)`}}><Icon name={'chevRight' as IconName} size={14} /></button>
            ) : <span style={{width: 22, flex: 'none'}} />}
            <span aria-hidden="true" className="pr-mono-tile">{monogram(latest.source_display_name)}</span>
            <span className="pr-src__text">
              <span className="pr-src__name"><span><Link className="pr-link" to={`/pipeline/runs/${encodeURIComponent(latest.run_id)}`}>{name}</Link></span>{replay && attemptTotal > 1 ? <span className="pr-replay">Rerun</span> : null}</span>
              {latest.manifest_version ? <span className="pr-muted">Version {latest.manifest_version}</span> : null}
            </span>
          </div>
          <RunCells run={latest} now={now} attemptTotal={attemptTotal} parent />
          <span className="pr-menu-cell">
            <button type="button" className="pr-more" aria-label="Run actions" aria-haspopup="menu" aria-expanded={menuOpen} onClick={() => setMenu(menuOpen ? null : lineage.rootRunId)}><Icon name="more" size={14} /></button>
            {menuOpen ? (
              <div role="menu" className="pr-menu">
                {items.map(item => {
                  const disabled = !item.ok || !canControl;
                  return (
                    <button key={item.kind} type="button" role="menuitem" aria-disabled={disabled} className={item.kind === 'delete' ? 'is-danger' : ''} style={{opacity: disabled ? 0.45 : 1}} title={!canControl ? 'Locked for your role by the platform administrator' : undefined} onClick={() => pick(item.kind, item.ok)}>
                      <Icon name={item.icon} size={14} />{item.label}
                    </button>
                  );
                })}
              </div>
            ) : null}
          </span>
        </div>
        {latest.state === 'SUCCEEDED' && latest.workflow_phase === 'READY_FOR_ENTITY_RESOLUTION' && latest.completion_label ? (
          <div className="pr-done"><Icon name="check" size={14} strokeWidth={2.5} /><span>{latest.completion_label}</span><Link className="dp-btn dp-btn--sm" to="/pipeline/stages">Open entity resolution gate<Icon name="arrow" size={12} /></Link></div>
        ) : null}
        {open ? older.map((attempt, position) => {
          const last = position === older.length - 1;
          return (
            <div key={attempt.run_id} className="pr-row pr-row--child">
              <span aria-hidden="true" className="pr-tree" style={{height: last ? '50%' : '100%', borderBottom: last ? '1.5px solid var(--color-border-strong)' : 0}} />
              <div className="pr-src pr-src--child"><Link className="pr-link pr-muted" to={`/pipeline/runs/${encodeURIComponent(attempt.run_id)}`}>Attempt {attempt.attempt_number}/{attemptTotal}</Link></div>
              <RunCells run={attempt} now={now} attemptTotal={attemptTotal} parent={false} />
              <span />
            </div>
          );
        }) : null}
      </div>
    );
  };

  const paged = usePaged(visible, 15, JSON.stringify([filter, replay]));
  return (
    <div className="pr" onClick={() => menu && setMenu(null)}>
      <PageHeader
        title="Processing Runs"
        description="Each source publication creates one processing run"
        live={<LiveIndicator updatedAt={updatedAt} refreshing={query.isFetching} onRefresh={() => void query.refetch()} />}
      />

      {failure ? (
        <section className="pr-card pr-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Not authorized to view processing runs' : failure.kind === 'error' ? 'Could not load processing runs' : 'Data processing runtime is not enabled'} code={failure.code} />
          {failure.kind !== 'not-configured' ? <button type="button" className="dp-btn" onClick={() => void query.refetch()}>Retry</button> : null}</section>
      ) : (
        <>
          <div className="pr-card pr-filters">
            <div className="pr-filters__row">
              <label className="pr-search"><Icon name="search" size={14} /><input value={filter.query} onChange={event => setFilter({...filter, query: event.target.value})} placeholder="Search by source name…" aria-label="Search processing runs" /></label>
              <div role="radiogroup" aria-label="Status" className="pr-seg-ctl">
                {STATE_FILTERS.map(option => (
                  <button key={option.key} type="button" role="radio" aria-checked={filter.state === option.key} className={filter.state === option.key ? 'is-on' : ''} onClick={() => setFilter({...filter, state: option.key})}>
                    {option.label}<span>{stateCount(lineages, option.key)}</span>
                  </button>
                ))}
              </div>
              <span style={{flex: 1}} />
              <label className="pr-switch"><button type="button" role="switch" aria-checked={replay} aria-label="Show earlier attempts" className={replay ? 'is-on' : ''} onClick={() => setReplay(!replay)}><span /></button>Show earlier attempts</label>
            </div>
            <div className="pr-filters__row">
              <span className="dp-overline">Stage</span>
              {PHASES.map(name => {
                const on = filter.phases.includes(name);
                return <button key={name} type="button" aria-pressed={on} className={`pr-pill${on ? ' is-on' : ''}`} onClick={() => setPhase(name)}>{on ? <Icon name="check" size={12} strokeWidth={2.5} /> : null}{PHASE_NAME[name] ?? name}<span>{phaseCount(name)}</span></button>;
              })}
            </div>
          </div>

          <section className="pr-card pr-table" aria-label="Run list">
            <div className="pr-scroll"><div className="pr-grid-min">
              <div className="pr-row pr-row--head"><span>Source</span><span>Attempt</span><span>Status</span><span>Stage</span><span>Progress</span><span>Running</span><span title="completed · failed · processing">Asset</span><span>Deadline</span><span /></div>
              {query.isPending ? Array.from({length: 4}, (_, index) => <div key={index} className="pr-row"><div className="dp-skeleton" style={{height: 20, gridColumn: '1 / -1'}} /></div>) : paged.items.map(row)}
              {!query.isPending && visible.length === 0 ? <div className="pr-empty">{lineages.length === 0 ? 'No processing runs — publish a source to start.' : 'No runs match the filters'}</div> : null}
            </div></div>
            <Pager {...paged.pager} noun="processing runs" />
          </section>
        </>
      )}

      {dialogView}
      {toast ? <div role="status" className={`pr-toast${toast.tone === 'error' ? ' is-error' : ''}`}><Icon name={toast.tone === 'error' ? 'alert' : 'check'} size={14} />{toast.text}</div> : null}
    </div>
  );
}
