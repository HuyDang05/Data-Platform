import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Modal} from 'antd';
import {useState} from 'react';
import {Link} from 'react-router-dom';
import {isApiError, requestLayer3Resync} from '../../../shared/api';
import {Icon} from '../../../shared/ui/Icon';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {describeCommandFailure} from '../../../shared/api/failure';
import {failureOf} from '../../../shared/api/failure';
import {
  appendSamples, capabilityOf, CODE_MESSAGE, codeTone, EMPTY_SAMPLES, HEALTH_TONE, KPI_DEFS, kpiValue, MODE_LABEL, MODES, REASON_LABEL, REASONS, RESULT_NOTE, RESULT_TONE, sparkPoints, SPARK, storeEntries,
  syncRows, type ResyncMode, type Samples, type SyncRow,
} from './storage.model';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processing-runs.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/quality.css';
import '../../../shared/styles/semantics.css';
import './storage.css';
import {statusLabel} from '../../../shared/status/statusMap';

interface ResyncResult {resync_id: string; state: string; safe_error_code?: string | null; mode: ResyncMode}

const number = new Intl.NumberFormat('en-GB');
const clock = new Intl.DateTimeFormat('en-GB', {hour: '2-digit', minute: '2-digit', second: '2-digit', timeZone: 'Asia/Ho_Chi_Minh'});
const clockOf = (iso: string) => { const date = new Date(iso); return Number.isNaN(date.getTime()) ? '—' : clock.format(date); };

/** Progress of every recent manifest sync: one row per manifest version, one bar per store. */
function SyncProgress({rows}: {rows: SyncRow[]}) {
  return (
    <section className="en-card" aria-label="Sync progress by manifest">
      <div className="en-card__head"><h2>Sync progress</h2></div>
      {rows.length === 0 ? <div className="en-pad"><span className="pr-muted">Nothing has been synced yet.</span></div> : null}
      {rows.map(row => (
        <div key={row.key} className={`sg-sync${row.active ? ' is-active' : ''}`}>
          <div className="sg-sync__head">
            <b className="sg-sync__src" title={row.scopeKey}>{row.source}</b>
            <span className="sg-sync__ver">Version {row.version}</span>
            <span className={`sg-health sg-health--${row.tone === 'running' || row.tone === 'pending' ? 'neutral' : row.tone} sg-sync__state is-${row.tone}`}>{row.tone === 'running' ? <span aria-hidden="true" className="sg-sync__pulse" /> : null}{row.label}</span>
            <span className="sg-sync__pct">{row.percent}%</span>
          </div>
          <span role="progressbar" aria-label={`Progress ${row.source} v${row.version}`} aria-valuenow={row.percent} aria-valuemin={0} aria-valuemax={100} className={`sg-sync__track is-${row.tone}`}><span style={{width: `${row.percent}%`}} /></span>
          <div className="sg-sync__stores">
            {row.stores.map(store => (
              <div key={store.code} className="sg-sync__store">
                <span>{store.name}</span>
                <span className="sg-sync__mini"><span style={{width: `${store.percent}%`}} /></span>
                <span className="sg-sync__num">{number.format(store.verified)}/{number.format(store.total)}{store.failed ? <em> · {number.format(store.failed)} {store.failed === 1 ? 'error' : 'errors'}</em> : null}</span>
              </div>
            ))}
            {row.stores.length === 0 ? <span className="pr-muted">{row.state === 'RUNNING' ? `Planning ${number.format(row.planned)} entries…` : 'No write jobs yet.'}</span> : null}
          </div>
          <div className="sg-sync__foot">Updated {clockOf(row.updatedAt)}{row.failed ? ` · ${number.format(row.failed)} errors` : ''}</div>
        </div>
      ))}
    </section>
  );
}

export function StoragePage() {
  const {session, can} = useSession();
  const client = useQueryClient();
  const statusQuery = useQuery(queries.layer3Status(session));
  const catalogQuery = useQuery(queries.catalogManifests(session));
  const status = statusQuery.data;
  const failure = failureOf(statusQuery.error);

  const [samples, setSamples] = useState<Samples>(EMPTY_SAMPLES);
  const [seen, setSeen] = useState(0);
  if (status && statusQuery.dataUpdatedAt !== seen) {
    setSeen(statusQuery.dataUpdatedAt);
    setSamples(appendSamples(samples, status));
  }

  const [mode, setMode] = useState<ResyncMode>('VERIFY_ONLY');
  const [reason, setReason] = useState('');
  const [scope, setScope] = useState('');
  const manifestId = '';
  const [err, setErr] = useState('');
  const [dialog, setDialog] = useState(false);
  const [result, setResult] = useState<ResyncResult | null>(null);
  const [failed, setFailed] = useState('');
  const canResync = can('layer3Resync');
  const scopes = catalogQuery.data?.items ?? [];
  const modeDef = MODES.find(item => item.key === mode)!;

  const resync = useMutation({
    mutationFn: () => requestLayer3Resync({mode, reason_code: reason, scope_key: scope || undefined, manifest_id: manifestId.trim() || undefined}),
    onSuccess: ({data}) => { setDialog(false); setFailed(''); setResult({...data, mode}); void client.invalidateQueries({queryKey: ['layer3-status']}); },
    onError: error => { setDialog(false); setFailed(isApiError(error) ? describeCommandFailure(error.code, error.status) : 'Could not send the command (UNKNOWN_ERROR).'); },
  });
  const ask = () => {
    if (!canResync) return;
    if (!reason) { setErr('Select a reason before sending.'); return; }
    setDialog(true);
  };
  const cap = status ? capabilityOf(status.capability) : null;
  const stores = status ? storeEntries(status) : [];
  const resultTone = result ? RESULT_TONE[result.state] ?? {tone: 'neutral', icon: 'history' as const} : null;
  const sourceOf = (scopeKey: string) => scopes.find(item => item.scope_key === scopeKey)?.source_display_name ?? undefined;
  const rows = status ? syncRows(status.jobs, sourceOf) : [];

  return (
    <div className="en sg">
      <PageHeader title="Knowledge Store Sync" description="Track how published data is materialized into the knowledge store"
        live={<LiveIndicator updatedAt={statusQuery.dataUpdatedAt} refreshing={statusQuery.isFetching} onRefresh={() => void statusQuery.refetch()} />}
      />
      {failure ? (
        <section className="en-card en-pad">
          <NotConfiguredState title={failure.kind === 'forbidden' ? 'You are not authorized to view the knowledge store' : failure.kind === 'error' ? 'Could not load knowledge store status' : 'Knowledge store is not enabled'} code={failure.code} />
          {failure.kind === 'forbidden' ? <span className="pr-muted">Requires the OPERATOR, AUDITOR or DATA_STEWARD role. <Link to="/settings">Open Settings</Link></span> : <span className="pr-muted">Other pages remain available.</span>}
        </section>
      ) : null}
      {statusQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 64}} /><div className="dp-skeleton" style={{height: 110}} /><div className="dp-skeleton" style={{height: 300}} /></div> : null}

      {status && cap ? (
        <>
          <div role="note" className={`sg-cap sg-cap--${cap.tone}`}><Icon name={cap.icon} size={18} /><div><b>{statusLabel(status.capability)}</b><span>{cap.message}</span></div></div>

          <SyncProgress rows={rows} />

          <div className="sg-stores">{stores.map(store => {
            const tone = HEALTH_TONE[store.health] ?? {tone: 'neutral', icon: 'minus' as const};
            return (
              <div key={store.code} className="en-card sg-store" aria-label={store.meta?.name ?? store.code}>
                <span className="sg-store__top"><span className="sg-store__icon"><Icon name={store.meta?.icon ?? 'db'} size={17} /></span><span><b>{store.meta?.name ?? store.code}</b><i>{store.meta?.tech ?? ''}</i></span></span>
                <span className={`sg-health sg-health--${tone.tone}`}><Icon name={tone.icon} size={10} />{statusLabel(store.health)}</span>
                <span className="sg-store__desc">{store.meta?.desc ?? ''}</span>
              </div>
            );
          })}{stores.length === 0 ? <div className="en-card en-pad"><span className="pr-muted">No data.</span></div> : null}</div>

          <div className="sg-kpis">{KPI_DEFS.filter(def => def.key !== 'lag_publish_to_receipt_ms').map(def => {
            const spark = sparkPoints(samples[def.key]);
            const bad = def.key === 'integrity_failures' && status.integrity_failures > 0;
            const color = bad ? 'var(--color-danger-fg)' : def.tone === 'warning' ? 'var(--color-warning-fg)' : def.key === 'integrity_failures' ? 'var(--color-success-fg)' : 'var(--color-running-fg)';
            return (
              <div key={def.key} className={`en-card sg-kpi${bad ? ' is-bad' : ''}`}>
                <span>{def.label}</span><span><b>{kpiValue(status, def.key)}</b><i>{def.unit}</i></span>
                <svg width="100%" height={SPARK.height} viewBox={`0 0 ${SPARK.width} ${SPARK.height}`} preserveAspectRatio="none" role="img" aria-label={`Activity ${def.label}`}>
                  <polyline points={spark.points} fill="none" stroke={color} strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
                  {spark.last ? <circle cx={spark.last.x} cy={spark.last.y} r="2.4" fill={color} /> : null}
                </svg>
              </div>
            );
          })}</div>

          <div className="sg-bottom">
            <section className="en-card" aria-label="Recent errors"><div className="en-card__head"><h2>Recent errors</h2></div>
              {status.safe_error_codes.map(code => <div key={code} className="sg-code"><span className={`sg-code__tag sg-code__tag--${codeTone(code)}`}>{code}</span><span>{CODE_MESSAGE[code] ?? 'See the audit log for details.'}</span></div>)}
              {status.safe_error_codes.length === 0 ? <div className="en-pad"><span className="pr-muted">No errors.</span></div> : null}
            </section>

            <section className="en-card" aria-label="Resync"><div className="en-card__head"><h2>Resync</h2></div>
              <div className="sg-form">
                <div><span className="qd-lbl">Mode *</span>
                  <div role="radiogroup" aria-label="Resync mode" className="sg-modes">{MODES.map(item => (
                    <button key={item.key} type="button" role="radio" aria-checked={mode === item.key} className={mode === item.key ? 'is-on' : undefined} onClick={() => setMode(item.key)}><b>{MODE_LABEL[item.key] ?? item.key}</b><span>{item.hint}</span></button>
                  ))}</div></div>
                <div className="sg-row">
                  <label><span>Reason *</span><select className="sm-select" aria-label="Reason" value={reason} onChange={event => { setReason(event.target.value); setErr(''); }}><option value="">Select a reason…</option>{REASONS.map(item => <option key={item} value={item}>{REASON_LABEL[item] ?? item}</option>)}</select></label>
                  <label><span>Source <i>(optional)</i></span><select className="sm-select" aria-label="Source" value={scope} onChange={event => setScope(event.target.value)}><option value="">All sources</option>{scopes.map(item => <option key={item.scope_key} value={item.scope_key}>{item.source_display_name ?? item.scope_key}</option>)}</select></label>
                </div>
                {err ? <span className="rv-err" role="alert">{err}</span> : null}
                <div className="sg-send"><button type="button" className="dp-btn dp-btn--primary" disabled={!canResync || resync.isPending} title={canResync ? '' : 'Locked for your role by the platform administrator'} onClick={ask}><Icon name="refresh" size={14} />Send command</button>
                  {!canResync ? <span className="sg-noRole"><Icon name="lock" size={13} />Sending commands is locked for your role</span> : null}</div>
                {failed ? <div role="alert" className="pr-note pr-note--warning"><Icon name="alert" size={16} /><span>{failed}</span></div> : null}
                {result && resultTone ? (
                  <div role="status" className={`sg-result sg-result--${resultTone.tone}`}>
                    <div className="sg-result__head"><Icon name={resultTone.icon} size={15} /><b>Resync result</b><span style={{flex: 1}} /><span>{statusLabel(result.state)}</span></div>
                    <div><span>Mode</span><span>{MODE_LABEL[result.mode] ?? result.mode}</span></div>{result.safe_error_code ? <div><span>Error code</span><span>{result.safe_error_code}</span></div> : null}
                    {RESULT_NOTE[result.state] ? <p>{RESULT_NOTE[result.state]}</p> : null}
                  </div>
                ) : null}
              </div>
            </section>
          </div>
        </>
      ) : null}

      <Modal open={dialog} centered width={520} closable={false} destroyOnHidden title={null} onCancel={() => setDialog(false)}
        footer={<div className="pr-dlg__foot"><button type="button" className="dp-btn" onClick={() => setDialog(false)}>Cancel</button><button type="button" className="dp-btn dp-btn--primary" disabled={resync.isPending} onClick={() => resync.mutate()}>{resync.isPending ? 'Sending…' : 'Confirm and send'}</button></div>}>
        <div className="pr-dlg" role="alertdialog" aria-label={`Confirm ${MODE_LABEL[mode] ?? mode}`}>
          <span className="pr-dlg__title"><span className={`pr-dlg__icon pr-dlg__icon--${modeDef.tone}`}><Icon name={mode === 'REPAIR' ? 'tri' : mode === 'REBUILD_TEST' ? 'refresh' : 'search'} size={16} /></span><b>Confirm: {MODE_LABEL[mode] ?? mode}</b></span>
          <span className="pr-dlg__body">{modeDef.impact}</span>
          <dl className="sg-dlg"><div><dt>Reason</dt><dd>{REASON_LABEL[reason] ?? (reason || '—')}</dd></div><div><dt>Source</dt><dd>{scopes.find(item => item.scope_key === scope)?.source_display_name ?? (scope || 'All sources')}</dd></div></dl>
        </div>
      </Modal>
    </div>
  );
}
