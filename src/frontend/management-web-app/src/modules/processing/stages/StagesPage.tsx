import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Modal} from 'antd';
import {useState, type ReactNode} from 'react';
import {Link} from 'react-router-dom';
import {apiRequest, isApiError} from '../../../shared/api';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {failureOf} from '../overview/overview.model';
import {
  BUILD_INDEX_ROUTE, buildIndexSchema, describeStartFailure, distribution, formatDuration, m08PhaseIndex, M08_PHASES, minimumSelection, progressOf, readyRuns,
  runProgressOf, snapshotOf, STAGES, stageMeta, stageQueries, START_ROUTE, startReceiptSchema, TAB_BADGE, tableOf,
  type StageKey, type StageSnapshot,
} from './stages.model';
import '../../../shared/styles/processing-runs.css';
import './stages.css';
import {useAutoDismiss} from '../../../shared/ui/useAutoDismiss';
import {statusLabel} from '../../../shared/status/statusMap';

type Toast = {tone: 'ok' | 'error'; text: string} | null;

function Kv({rows}: {rows: {k: string; v: ReactNode}[]}) {
  return <div className="sg-kv">{rows.map(row => <div key={row.k}><span>{row.k}</span><span>{row.v}</span></div>)}</div>;
}

export function StagesPage() {
  const {session, can} = useSession();
  const client = useQueryClient();
  const [tab, setTab] = useState<StageKey>('m05');
  const [selected, setSelected] = useState<Record<StageKey, string[]>>({m05: [], m06: [], m07: [], m08: []});
  const [refresh5, setRefresh5] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [toast, setToast] = useState<Toast>(null);
  useAutoDismiss(toast, setToast, null);

  const readiness = {m05: useQuery(stageQueries.readiness(session, 'm05')), m06: useQuery(stageQueries.readiness(session, 'm06')), m07: useQuery(stageQueries.readiness(session, 'm07')), m08: useQuery(stageQueries.readiness(session, 'm08'))};
  const progress = {m05: useQuery(stageQueries.progress(session, 'm05')), m06: useQuery(stageQueries.progress(session, 'm06')), m07: useQuery(stageQueries.progress(session, 'm07'))};
  // Backend reason messages are Vietnamese; the console shows English labels derived from the code.
  const reasons: Record<string, string> = {};
  const canControl = can('runControl');

  const snapshots: StageSnapshot[] = [];
  for (const meta of STAGES) {
    const prog = progressOf(meta.key, meta.key === 'm08' ? undefined : progress[meta.key as 'm05'].data, readiness[meta.key].data);
    snapshots.push(snapshotOf(meta, snapshots[snapshots.length - 1] ?? null, prog, readiness[meta.key].data, readiness[meta.key].isError));
  }
  const meta = stageMeta(tab);
  const snap = snapshots.find(item => item.key === tab)!;
  const data = readiness[tab].data;
  const failure = failureOf(readiness[tab].error);
  const stageProgress = tab === 'm08' ? undefined : progress[tab as 'm05'].data;
  const prog = progressOf(tab, stageProgress, data);
  const table = tableOf(tab, data, reasons);
  const readyIds = new Set(readyRuns(data).map(item => item.run_id));
  const chosen = selected[tab].filter(id => readyIds.has(id));
  const need = minimumSelection(tab, data);
  const locked = snap.state === 'LOCKED';
  const busy = snap.state === 'RUNNING';
  const rerun = snap.state === 'DONE';
  const model = tab === 'm06' ? (data?.model ?? stageProgress?.model) : undefined;
  const modelOn = model?.status === 'CONFIGURED';
  const dense = Boolean(tab === 'm07' && data?.profiles?.dense?.ready);
  const okSelection = chosen.length >= need;
  const primaryOff = !canControl || locked || busy || !okSelection || snap.state === 'OFF';
  const hint = locked ? meta.lock : !okSelection ? (tab === 'm05' ? `Select at least ${need} ready sources to start (selected ${chosen.length}).` : 'Select at least 1 ready run.') : !canControl ? 'Locked for your role by the platform administrator.' : '';
  const label = busy ? `Running… ${Math.round(snap.percent)}%` : rerun ? `Rerun ${meta.actionLabel}` : tab === 'm05' ? `Start entity resolution (${chosen.length} ${chosen.length === 1 ? 'source' : 'sources'})` : `Start ${meta.actionLabel}`;
  const all = [...Object.values(readiness), ...Object.values(progress)];
  const updatedAt = Math.max(...all.map(query => query.dataUpdatedAt));
  const sourceName = (id: string) => data?.items.find(item => item.run_id === id)?.source_display_name ?? id.slice(0, 8);

  const start = useMutation({
    mutationFn: async () => {
      const body: Record<string, unknown> = {run_ids: chosen};
      if (tab === 'm06' && refresh5) body.refresh_entity_resolution = true;
      return apiRequest(START_ROUTE[tab], {method: 'POST', body, schema: startReceiptSchema, idempotent: true});
    },
    onSuccess: result => {
      setConfirm(false);
      setSelected(current => ({...current, [tab]: []}));
      setToast({tone: 'ok', text: `Command sent · ${meta.name} · ${chosen.length} ${chosen.length === 1 ? 'run' : 'runs'} · ${statusLabel(result.data.outcome ?? 'QUEUED')}`});
      void client.invalidateQueries({queryKey: ['pipeline']});
    },
    onError: error => {
      setConfirm(false);
      setToast({tone: 'error', text: isApiError(error) ? describeStartFailure(error.code, error.status, reasons) : 'Could not send the command (UNKNOWN_ERROR).'});
    },
  });
  const build = useMutation({
    mutationFn: () => apiRequest(BUILD_INDEX_ROUTE, {method: 'POST', schema: buildIndexSchema, idempotent: true}),
    onSuccess: result => {
      setToast({tone: 'ok', text: `Index built · ${result.data.chunks ?? 0} chunks${result.data.dense_configured ? ' · BM25 + dense' : ' · BM25 only'}`});
      void client.invalidateQueries({queryKey: ['pipeline']});
    },
    onError: error => setToast({tone: 'error', text: isApiError(error) ? describeStartFailure(error.code, error.status, reasons) : 'Could not build the index.'}),
  });
  const toggle = (runId: string) => {
    if (locked) return;
    setSelected(current => ({...current, [tab]: current[tab].includes(runId) ? current[tab].filter(id => id !== runId) : [...current[tab], runId]}));
  };

  const runProg = runProgressOf(tab, stageProgress, data, new Set(chosen));
  const counts = prog?.counts;
  const segs = counts ? ([['succeeded', counts.succeeded], ['running', counts.running], ['queued', counts.queued], ['failed', counts.failed]] as const).filter(([, n]) => n > 0) : [];
  const phaseIndex = m08PhaseIndex(data);
  const totals = Object.entries(stageProgress?.totals ?? {});
  // One grid for the whole table (rows are subgrids): columns follow their content, so badges never overlap.
  const gridTemplate = `20px minmax(150px,1.3fr) max-content ${table.heads.map(() => 'minmax(max-content,1fr)').join(' ')} max-content minmax(90px,1fr)`;
  const thresholds = data?.bundle?.thresholds;
  const failBelow = thresholds ? thresholds.fail_below_bp / 100 : 0;
  const passFrom = thresholds ? thresholds.pass_from_bp / 100 : 0;
  const remaining = stageProgress?.estimate?.remaining_seconds;

  return (
    <div className="sg">
      <PageHeader
        title="Stage Orchestration"
        description="Run the four processing stages in order and track progress"
        live={<LiveIndicator updatedAt={updatedAt} refreshing={all.some(query => query.isFetching)} onRefresh={() => void client.invalidateQueries({queryKey: ['pipeline']})} />}
      />

      <div role="tablist" aria-label="Stage" className="sg-tabs">
        {STAGES.map((stage, index) => {
          const item = snapshots[index]!;
          const on = tab === stage.key;
          const badge = TAB_BADGE[item.state];
          return (
            <button key={stage.key} type="button" role="tab" aria-selected={on} className={`sg-tab${on ? ' is-on' : ''}${item.state === 'LOCKED' ? ' is-locked' : ''}`} onClick={() => setTab(stage.key)}>
              <span className="sg-tab__head">
                <span className={`sg-num sg-num--${item.state}`}>{item.state === 'LOCKED' ? <Icon name="lock" size={13} /> : item.state === 'DONE' ? <Icon name="check" size={14} strokeWidth={2.5} /> : stage.n}</span>
                <span className="sg-tab__name"><b>{stage.name}</b></span>
              </span>
              <span className="sg-tab__foot"><StatusBadge code={badge.code} label={badge.label} size="sm" /><span>{item.sub}</span></span>
              {index < STAGES.length - 1 ? <span aria-hidden="true" className="sg-tab__arrow"><Icon name="arrow" size={14} /></span> : null}
            </button>
          );
        })}
      </div>

      {locked ? <div role="note" className="pr-note pr-note--neutral"><Icon name="lock" size={16} /><span><b>This stage is locked.</b> {meta.lock}</span></div> : null}

      <section className="sg-card" aria-label="Readiness and run selection">
        <div className="sg-card__head"><h2>Select runs</h2></div>
        <div className="sg-body">
          {failure ? <NotConfiguredState title={failure.kind === 'forbidden' ? 'Not authorized to view this stage' : failure.kind === 'error' ? 'Could not load data' : `${meta.name} not enabled`} code={failure.code} /> : null}
          {!failure && tab === 'm05' ? <div role="note" className="pr-note pr-note--running"><Icon name="info" size={16} /><span>Select at least <b>2 different sources</b> with completed normalization to link across sources.</span></div> : null}
          {!failure && tab === 'm06' ? (
            <>
              {model && modelOn ? (
                <div className="sg-model"><span><Icon name="check" size={16} />Gemini assists document understanding{model.model ? ` (${model.model})` : ''}</span></div>
              ) : model ? (
                <div role="note" className="pr-note pr-note--warning"><Icon name="tri" size={16} /><span><b>Rules only.</b> Gemini is unavailable, so fewer document insights will be extracted.</span></div>
              ) : null}
              <details className="sg-tech"><summary>Applied config</summary>
                {(data?.bindings ?? []).length === 0 ? <p className="pr-muted sg-pad">No config yet.</p> : (data?.bindings ?? []).map(item => (
                  <div key={`${item.kind}-${item.object_id}`} className="sg-binding"><span className="pr-mono-md">{item.kind}</span><IdChip value={item.object_id} /><span className="pr-mono-md">v{item.version}</span>{item.checksum ? <IdChip value={item.checksum} /> : <span />}<StatusBadge code={item.state} size="sm" />{item.current ? <span title="current"><Icon name="check" size={15} /></span> : <span />}</div>
                ))}
              </details>
            </>
          ) : null}
          {!failure && tab === 'm07' ? (
            <details className="sg-tech"><summary>Chunking & index config</summary><div className="sg-two">
              <div className="sg-sub"><div className="sg-sub__title">Chunking <span className="pr-mono-md">{data?.policy ? `${data.policy.policy_id}@${data.policy.version}` : '—'}</span></div>
                {data?.policy ? <Kv rows={[
                  {k: 'input_mode', v: data.policy.input_mode}, {k: 'asset_scope', v: data.policy.asset_scope},
                  ...(data.policy.chunk ? [{k: 'min_tokens', v: data.policy.chunk.min_tokens}, {k: 'target_tokens', v: data.policy.chunk.target_tokens}, {k: 'hard_max_tokens', v: data.policy.chunk.hard_max_tokens}, {k: 'overlap_tokens', v: data.policy.chunk.overlap_tokens}] : []),
                  {k: 'tokenizer', v: data.policy.tokenizer ?? '—'}, {k: 'masking', v: data.policy.masking.join(', ') || '—'},
                ]} /> : <p className="pr-muted sg-pad">No config yet.</p>}
              </div>
              {data?.profiles ? [
                {title: 'Keyword search', ready: data.profiles.lexical.ready, reason: null as string | null | undefined, rows: [{k: 'execution_kind', v: data.profiles.lexical.execution_kind}, {k: 'tokenizer', v: data.profiles.lexical.tokenizer ?? '—'}, {k: 'ready', v: String(data.profiles.lexical.ready)}]},
                {title: `Semantic search ${data.profiles.dense?.model_id ?? ''}`.trim(), ready: Boolean(data.profiles.dense?.ready), reason: data.profiles.dense?.reason ?? (data.profiles.dense ? null : 'Dense profile not configured.'), rows: data.profiles.dense ? [{k: 'dimension', v: data.profiles.dense.dimension ?? '—'}, {k: 'device', v: data.profiles.dense.device ?? '—'}, {k: 'dtype', v: data.profiles.dense.dtype ?? '—'}, {k: 'loaded', v: String(data.profiles.dense.loaded ?? false)}] : []},
              ].map(profile => (
                <div key={profile.title} className={`sg-sub${profile.ready ? '' : ' is-warn'}`}><div className="sg-sub__title">{profile.title}<StatusBadge code={profile.ready ? 'AVAILABLE' : 'NOT_CONFIGURED'} label={profile.ready ? 'Ready' : 'Not ready'} size="sm" /></div>
                  <Kv rows={profile.rows} />{profile.reason ? <p className="sg-reason">{profile.reason}</p> : null}</div>
              )) : null}
            </div></details>
          ) : null}
          {!failure && tab === 'm08' ? (
            <>
              <div className="sg-two">
                <details className="sg-tech sg-sub"><summary>Quality rule bundle</summary>
                  {data?.bundle ? <Kv rows={[{k: 'bundle_id', v: data.bundle.bundle_id}, {k: 'checksum', v: data.bundle.checksum ? <IdChip value={data.bundle.checksum} /> : '—'}, {k: 'rule count', v: data.bundle.rules.length}, {k: 'fail_below', v: `${failBelow.toFixed(2)}%`}, {k: 'pass_from', v: `${passFrom.toFixed(2)}%`}]} /> : <p className="pr-muted sg-pad">No data.</p>}
                </details>
                {thresholds ? (
                  <div className="sg-sub sg-pad"><span className="sg-sub__title">Quality thresholds ({data?.bundle?.rules.length ?? 0} rules)</span>
                    <div role="img" aria-label={`Fail below ${failBelow}%, review from ${failBelow}% to ${passFrom}%, pass from ${passFrom}%`} className="sg-gate">
                      <span style={{flex: failBelow}} className="sg-gate__fail">Fail</span><span style={{flex: Math.max(passFrom - failBelow, 0)}} className="sg-gate__review">Needs review</span><span style={{flex: Math.max(100 - passFrom, 0)}} className="sg-gate__pass">Pass</span>
                    </div>
                    <div className="sg-gate__ticks"><span>0%</span><span>{failBelow.toFixed(0)}%</span><span>{passFrom.toFixed(0)}%</span><span>100%</span></div>
                  </div>
                ) : null}
              </div>
              <div role="note" className="pr-note pr-note--warning"><Icon name="tri" size={16} /><span><b>Run record sources (MongoDB) first, then documents</b> — quality review cross-checks between sources.</span></div>
            </>
          ) : null}

          {!failure ? (
            <div className="sg-tablewrap"><div className="sg-table" style={{gridTemplateColumns: gridTemplate}}>
              <div className="sg-trow sg-trow--head"><span /><span>Source</span><span>Run</span>{table.heads.map(head => <span key={head}>{head}</span>)}<span>Ready</span><span>Block reason</span></div>
              {table.rows.map(row => {
                const on = chosen.includes(row.runId);
                return (
                  <div key={row.runId} className={`sg-trow${on ? ' is-on' : ''}${row.ready ? '' : ' is-off'}`}>
                    <input type="checkbox" checked={on} disabled={!row.ready || locked} onChange={() => toggle(row.runId)} aria-label={`Select ${row.source}`} />
                    <span className="sg-src"><span aria-hidden="true" className="pr-mono-tile">{row.source.slice(0, 2)}</span><span>{row.source}</span></span>
                    <span><IdChip value={row.runId} /></span>
                    {row.cells.map((cell, index) => <span key={index} className={cell.mono ? 'pr-mono-md' : ''}>{cell.badge ? <StatusBadge code={cell.badge.code} label={cell.badge.label} size="sm" /> : cell.text}{cell.lines?.filter(Boolean).map(line => <span key={line} className="sg-line">{line}</span>)}</span>)}
                    <span><StatusBadge code={row.ready ? 'SUCCEEDED' : 'BLOCKED'} label={row.ready ? 'ready' : 'not ready'} size="sm" /></span>
                    <span className={row.ready ? 'pr-dash' : 'sg-block'}>{row.reason}</span>
                  </div>
                );
              })}
              {readiness[tab].isPending ? <div className="pr-empty">Loading readiness…</div> : null}
              {!readiness[tab].isPending && table.rows.length === 0 ? <div className="pr-empty">No processing runs to select — publish a manifest and run orchestration–normalization first.</div> : null}
            </div></div>
          ) : null}
          {!failure && tab === 'm06' ? <label className="sg-check"><input type="checkbox" checked={refresh5} onChange={event => setRefresh5(event.target.checked)} />Rerun entity resolution first <code>can_refresh_m05</code></label> : null}
        </div>
      </section>

      <section className="sg-card sg-actions" aria-label="Action">
        <div className="sg-actions__text"><span>{meta.impact({model: modelOn, dense})}</span>{hint ? <span className="sg-hint">{hint}</span> : null}</div>
        {tab === 'm07' ? <button type="button" className="dp-btn" disabled={!canControl || build.isPending || !(snap.state === 'DONE' || (stageProgress?.totals.chunks ?? 0) > 0)} onClick={() => build.mutate()}><Icon name="refresh" size={14} className={build.isPending ? 'dp-spin' : undefined} />Build search index</button> : null}
        <button type="button" className="dp-btn dp-btn--primary" disabled={primaryOff || start.isPending} onClick={() => setConfirm(true)}><Icon name={busy ? 'refresh' : 'play'} size={14} className={busy ? 'dp-spin' : undefined} />{label}</button>
      </section>

      <section className="sg-card" aria-label="Live progress">
        <div className="sg-card__head"><h2>Progress</h2>{prog ? <StatusBadge code={prog.state} size="sm" /> : null}<span style={{flex: 1}} /></div>
        <div className="sg-body">
          <div className="sg-bar">
            <div className="sg-bar__top"><b>{Math.round(prog?.percent ?? 0)}%</b><span role="progressbar" aria-label="Stage progress" aria-valuenow={Math.round(prog?.percent ?? 0)} aria-valuemin={0} aria-valuemax={100} className="sg-bar__track"><span style={{width: `${Math.min(100, prog?.percent ?? 0)}%`}} /></span></div>
            {segs.length ? <div role="img" aria-label={segs.map(([k, n]) => `${k} ${n}`).join(', ')} className="pr-steps__bar" style={{height: 10}}>{segs.map(([k, n]) => <span key={k} title={`${k}: ${n}`} className={`pr-seg pr-seg--${k === 'succeeded' ? 'done' : k === 'queued' ? 'pending' : k}`} style={{flex: `${n} 0 0`}} />)}</div> : null}
            {segs.length ? <div className="sg-legend">{segs.map(([k, n]) => <span key={k}>{k} <b>{n}</b></span>)}</div> : null}
          </div>
          <div className="sg-stats">
            <div><span>Estimated remaining</span><b>{busy && remaining != null ? `~${formatDuration(remaining)}` : busy ? '—' : snap.state === 'DONE' ? '0:00' : '—'}</b></div>
            <div><span>Throughput</span><b>{stageProgress?.estimate?.records_per_minute ? `${stageProgress.estimate.records_per_minute.toLocaleString('en-GB')} ${meta.unit}` : '—'}</b></div>
            <div><span>Steps done</span><b>{counts ? `${counts.succeeded}/${counts.steps}` : '—'}</b></div>
          </div>

          {tab === 'm05' ? <div className="sg-sub"><div className="sg-sub__title">Entity resolution summary{stageProgress?.workload_total != null ? ` · workload ${stageProgress.workload_total.toLocaleString('en-GB')}` : ''}</div>
            <div className="sg-totals">{totals.map(([k, v]) => <div key={k}><b>{v == null ? '—' : v.toLocaleString('en-GB')}</b><span title={k}>{k.replace(/_/g, ' ')}</span></div>)}</div>
            {runProg.some(item => item.note.startsWith('queued')) ? <span className="pr-muted sg-pad">Queued behind another source (entity resolution uses one shared worker).</span> : null}
            <span className="pr-muted sg-pad">Entity resolution runs on a single worker (organization-wide blocking index) — sources run sequentially.</span></div> : null}
          {tab === 'm06' && stageProgress ? <div className="sg-three">{([['artifacts_by_kind', stageProgress.artifacts_by_kind], ['artifacts_by_disposition', stageProgress.artifacts_by_disposition], ['artifacts_by_tier', stageProgress.artifacts_by_tier]] as const).map(([title, values]) => (
            <div key={title} className="sg-sub"><div className="sg-sub__title">{title}</div>{distribution(values).map(item => <div key={item.key} className="sg-dist"><span>{item.key}</span><span><span style={{width: `${item.width}%`}} /></span><b>{item.n.toLocaleString('en-GB')}</b></div>)}{distribution(values).length === 0 ? <p className="pr-muted sg-pad">No artifacts yet.</p> : null}</div>
          ))}</div> : null}
          {tab === 'm07' && stageProgress ? <div className="sg-sub"><div className="sg-totals">{Object.entries(stageProgress.totals).map(([k, v]) => <div key={k}><b>{v == null ? '—' : v.toLocaleString('en-GB')}</b><span title={k}>{k.replace(/_/g, ' ')}</span></div>)}</div>
            <div className="sg-sets"><div className="sg-sets__row sg-sets__row--head"><span>Embedding set</span><span>Vectors</span><span>Dimensions</span><span>Sealed at</span></div>
              {Object.entries(stageProgress.embedding_sets).map(([k, item]) => <div key={k} className="sg-sets__row"><span className="pr-mono-md">{k}</span><span>{item.vector_count.toLocaleString('en-GB')}</span><span>{item.dimension || '—'}</span><span>{item.sealed_at ?? 'not sealed'}</span></div>)}
              {Object.keys(stageProgress.embedding_sets).length === 0 ? <div className="pr-empty">No embedding set — click &quot;Build index&quot; after chunking completes.</div> : null}</div></div> : null}
          {tab === 'm08' ? <div className="sg-sub"><div className="sg-sub__title">Quality review phases{phaseIndex != null ? ` · step ${Math.min(phaseIndex, 9)}/9` : ''}</div>
            <div className="sg-phases">{M08_PHASES.map(([code, text], index) => {
              const done = phaseIndex != null && index < phaseIndex;
              const current = phaseIndex != null && index === phaseIndex && phaseIndex < M08_PHASES.length;
              return <div key={code} className={`sg-phase${done ? ' is-done' : current ? ' is-cur' : ''}`}><span><Icon name={(done ? 'check' : current ? 'refresh' : 'minus') as IconName} size={12} strokeWidth={2.5} /></span><b>{text}</b><i>{code}</i></div>;
            })}</div>
            {(data?.items ?? []).filter(item => item.evaluation).map(item => (
              <div key={item.run_id} className="sg-gaterow"><span>Quality gate · {item.source_display_name ?? item.run_id.slice(0, 8)}</span><StatusBadge code={item.evaluation!.gate === 'PASS' ? 'SUCCEEDED' : item.evaluation!.gate === 'FAIL' ? 'FAILED' : 'REVIEW_REQUIRED'} label={item.evaluation!.gate} size="sm" /><span className="pr-mono-md">{item.evaluation!.content_score_bp == null ? '—' : `${(item.evaluation!.content_score_bp / 100).toFixed(2)}%`}</span><span style={{flex: 1}} /><Link to="/quality">View report<Icon name="arrow" size={14} /></Link></div>
            ))}</div> : null}

          <div className="sg-sub"><div className="sg-sub__title">Per run</div>
            {runProg.map(item => (
              <div key={item.runId} className="sg-run">
                <div className="sg-run__top"><b>{item.source}</b><span role="progressbar" aria-label={`Progress ${item.source}`} aria-valuenow={Math.round(item.percent)} aria-valuemin={0} aria-valuemax={100} className="sg-bar__track"><span style={{width: `${Math.min(100, item.percent)}%`}} /></span><span className="pr-mono-md">{Math.round(item.percent)}%</span><span className="pr-muted">{item.note}</span></div>
                {item.running.length ? <div className="pr-mods">{item.running.slice(0, 4).map(text => <span key={text} className="pr-mod"><span aria-hidden="true" className="pr-pulse" />{text}</span>)}</div> : null}
                {item.failed.slice(0, 3).map(fail => <div key={`${fail.code}-${fail.message}`} role="alert" className="sg-err"><Icon name="alert" size={14} /><div><code>{fail.code}</code><span>{fail.message}</span></div></div>)}
              </div>
            ))}
            {runProg.length === 0 ? <p className="pr-muted sg-pad">{chosen.length ? 'No progress yet — click start to run.' : 'No runs selected.'}</p> : null}
          </div>
        </div>
      </section>

      <Modal open={confirm} centered width={520} closable={false} destroyOnHidden title={null} onCancel={() => setConfirm(false)}
        footer={<div className="pr-dlg__foot"><button type="button" className="dp-btn" onClick={() => setConfirm(false)}>Cancel</button><button type="button" className="dp-btn dp-btn--primary" disabled={start.isPending} onClick={() => start.mutate()}>{start.isPending ? 'Sending…' : rerun ? 'Rerun' : 'Start'}</button></div>}>
        <div className="pr-dlg" role="alertdialog" aria-label={`${rerun ? 'Rerun' : 'Start'} ${meta.name}?`}>
          <span className="pr-dlg__title"><span className="pr-dlg__icon pr-dlg__icon--warning"><Icon name={rerun ? 'refresh' : 'play'} size={16} /></span><b>{rerun ? 'Rerun' : 'Start'} {meta.name}?</b></span>
          <span className="pr-dlg__body">{meta.impact({model: modelOn, dense})}</span>
          <ul className="sg-list">{chosen.map(id => <li key={id}>{sourceName(id)} · <code>{id.slice(0, 4)}…{id.slice(-4)}</code></li>)}</ul>
          {tab === 'm06' && refresh5 ? <div role="note" className="pr-note pr-note--warning"><Icon name="tri" size={16} /><span>Entity resolution will rerun before semantic enrichment.</span></div> : null}
          {rerun ? <div role="note" className="pr-note pr-note--warning"><Icon name="tri" size={16} /><span>Rerunning overwrites current results; completed downstream stages must be rerun afterwards.</span></div> : null}
        </div>
      </Modal>
      {toast ? <div role="status" className={`pr-toast${toast.tone === 'error' ? ' is-error' : ''}`}><Icon name={toast.tone === 'error' ? 'alert' : 'check'} size={14} />{toast.text}</div> : null}
    </div>
  );
}
