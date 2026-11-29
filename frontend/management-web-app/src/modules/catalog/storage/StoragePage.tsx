import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Modal} from 'antd';
import {useState} from 'react';
import {Link} from 'react-router-dom';
import {COMMAND_ROLES, isApiError, requestLayer3Resync} from '../../../shared/api';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {describeCommandFailure} from '../../../shared/api/failure';
import {failureOf} from '../../../shared/api/failure';
import {
  appendSamples, capabilityOf, CODE_MESSAGE, codeTone, EMPTY_SAMPLES, HEALTH_TONE, KPI_DEFS, kpiValue, MODES, REASONS, RESULT_NOTE, RESULT_TONE, sparkPoints, SPARK, storeEntries,
  type ResyncMode, type Samples,
} from './storageModel';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/quality.css';
import '../../../shared/styles/semantics.css';
import './storage.css';

interface ResyncResult {resync_id: string; state: string; safe_error_code?: string | null; mode: ResyncMode}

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
  const [manifestId, setManifestId] = useState('');
  const [err, setErr] = useState('');
  const [dialog, setDialog] = useState(false);
  const [result, setResult] = useState<ResyncResult | null>(null);
  const [failed, setFailed] = useState('');
  const canResync = can(COMMAND_ROLES.layer3Resync);
  const scopes = catalogQuery.data?.items ?? [];
  const modeDef = MODES.find(item => item.key === mode)!;

  const resync = useMutation({
    mutationFn: () => requestLayer3Resync({mode, reason_code: reason, scope_key: scope || undefined, manifest_id: manifestId.trim() || undefined}),
    onSuccess: ({data}) => { setDialog(false); setFailed(''); setResult({...data, mode}); void client.invalidateQueries({queryKey: ['layer3-status']}); },
    onError: error => { setDialog(false); setFailed(isApiError(error) ? describeCommandFailure(error.code, error.status) : 'Không gửi được lệnh (UNKNOWN_ERROR).'); },
  });
  const ask = () => {
    if (!canResync) return;
    if (!reason) { setErr('Chọn reason_code trước khi gửi lệnh.'); return; }
    setDialog(true);
  };
  const cap = status ? capabilityOf(status.capability) : null;
  const stores = status ? storeEntries(status) : [];
  const resultTone = result ? RESULT_TONE[result.state] ?? {tone: 'neutral', icon: 'history' as const} : null;

  return (
    <div className="en sg">
      <PageHeader
        overline="L5-M04 · Data Catalog & Lineage" title="Đồng bộ Layer 3" description="Layer 3 kéo manifest M08, xác minh checksum và ghi receipt — Control Plane chỉ quan sát và ra lệnh resync"
        live={<LiveIndicator updatedAt={statusQuery.dataUpdatedAt} refreshing={statusQuery.isFetching} onRefresh={() => void statusQuery.refetch()} />}
      />
      {failure ? (
        <section className="en-card en-pad">
          <NotConfiguredState title={failure.kind === 'forbidden' ? 'Bạn không có quyền xem trạng thái Layer 3' : failure.kind === 'error' ? 'Không tải được trạng thái Layer 3' : 'Layer 3 catalog chưa bật'} code={failure.code} />
          {failure.kind === 'forbidden' ? <span className="pr-muted">Cần một trong các role OPERATOR, AUDITOR hoặc DATA_STEWARD. Lệnh resync chỉ dành cho OPERATOR. <Link to="/settings">Mở Thiết lập</Link></span> : <span className="pr-muted">Các trang khác vẫn dùng được.</span>}
        </section>
      ) : null}
      {statusQuery.isPending ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 64}} /><div className="dp-skeleton" style={{height: 110}} /><div className="dp-skeleton" style={{height: 300}} /></div> : null}

      {status && cap ? (
        <>
          <div role="note" className={`sg-cap sg-cap--${cap.tone}`}><Icon name={cap.icon} size={18} /><div><b>capability · {status.capability}</b><span>{cap.message}</span></div></div>

          <div className="sg-stores">{stores.map(store => {
            const tone = HEALTH_TONE[store.health] ?? {tone: 'neutral', icon: 'minus' as const};
            return (
              <div key={store.code} className="en-card sg-store" aria-label={`Store ${store.code}`}>
                <span className="sg-store__top"><span className="sg-store__icon"><Icon name={store.meta?.icon ?? 'db'} size={17} /></span><span><b>{store.code}</b><i>{store.meta?.name ?? 'Store Layer 3'}</i></span></span>
                <span className={`sg-health sg-health--${tone.tone}`} title="store_health"><Icon name={tone.icon} size={10} />{store.health}</span>
                <span className="sg-store__tech">{store.meta?.tech ?? '—'}</span><span className="sg-store__desc">{store.meta?.desc ?? ''}</span>
              </div>
            );
          })}{stores.length === 0 ? <div className="en-card en-pad"><span className="pr-muted">Layer 3 chưa báo cáo store nào.</span></div> : null}</div>

          <div className="sg-kpis">{KPI_DEFS.map(def => {
            const spark = sparkPoints(samples[def.key]);
            const bad = def.key === 'integrity_failures' && status.integrity_failures > 0;
            const color = bad ? 'var(--color-danger-fg)' : def.tone === 'warning' ? 'var(--color-warning-fg)' : def.key === 'integrity_failures' ? 'var(--color-success-fg)' : 'var(--color-running-fg)';
            return (
              <div key={def.key} className={`en-card sg-kpi${bad ? ' is-bad' : ''}`}>
                <span>{def.label}</span><span><b>{kpiValue(status, def.key)}</b><i>{def.unit}</i></span><code>{def.key}</code>
                <svg width="100%" height={SPARK.height} viewBox={`0 0 ${SPARK.width} ${SPARK.height}`} preserveAspectRatio="none" role="img" aria-label={`Biểu đồ ${def.label} qua các lần poll`}>
                  <polyline points={spark.points} fill="none" stroke={color} strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
                  {spark.last ? <circle cx={spark.last.x} cy={spark.last.y} r="2.4" fill={color} /> : null}
                </svg>
              </div>
            );
          })}</div>

          <div className="sg-bottom">
            <section className="en-card" aria-label="Mã lỗi an toàn"><div className="en-card__head"><h2>Mã lỗi an toàn</h2></div>
              {status.safe_error_codes.map(code => <div key={code} className="sg-code"><span className={`sg-code__tag sg-code__tag--${codeTone(code)}`}>{code}</span><span>{CODE_MESSAGE[code] ?? 'Mã lỗi an toàn do Layer 3 báo cáo; xem Audit để biết chi tiết.'}</span></div>)}
              {status.safe_error_codes.length === 0 ? <div className="en-pad"><span className="pr-muted">Layer 3 không báo mã lỗi nào.</span></div> : null}
            </section>

            <section className="en-card" aria-label="Resync"><div className="en-card__head"><h2>Resync</h2><span>Yêu cầu Layer 3 xác minh hoặc dựng lại từ manifest</span></div>
              <div className="sg-form">
                <div><span className="qd-lbl">Chế độ (mode) *</span>
                  <div role="radiogroup" aria-label="Chế độ resync" className="sg-modes">{MODES.map(item => (
                    <button key={item.key} type="button" role="radio" aria-checked={mode === item.key} className={mode === item.key ? 'is-on' : undefined} onClick={() => setMode(item.key)}><b>{item.key}</b><span>{item.hint}</span></button>
                  ))}</div></div>
                <div className="sg-row">
                  <label><span>reason_code *</span><select className="sm-select" aria-label="reason_code" value={reason} onChange={event => { setReason(event.target.value); setErr(''); }}><option value="">Chọn lý do…</option>{REASONS.map(item => <option key={item} value={item}>{item}</option>)}</select></label>
                  <label><span>scope_key <i>(tuỳ chọn)</i></span><select className="sm-select" aria-label="scope_key" value={scope} onChange={event => setScope(event.target.value)}><option value="">Toàn bộ tổ chức</option>{scopes.map(item => <option key={item.scope_key} value={item.scope_key}>{item.scope_key} · {item.source_display_name ?? '—'}</option>)}</select></label>
                </div>
                <label><span>manifest_id <i>(tuỳ chọn — để trống = manifest hiện hành)</i></span><input aria-label="manifest_id" value={manifestId} placeholder="vd. 7c04e9b2a15d4836…" onChange={event => setManifestId(event.target.value)} /></label>
                {err ? <span className="rv-err" role="alert">{err}</span> : null}
                <div className="sg-send"><button type="button" className="dp-btn dp-btn--primary" disabled={!canResync || resync.isPending} title={canResync ? '' : 'Cần role OPERATOR'} onClick={ask}><Icon name="refresh" size={14} />Gửi lệnh resync</button>
                  {!canResync ? <span className="sg-noRole"><Icon name="lock" size={13} />Chỉ role OPERATOR mới gửi được lệnh</span> : null}</div>
                {failed ? <div role="alert" className="pr-note pr-note--warning"><Icon name="alert" size={16} /><span>{failed}</span></div> : null}
                {result && resultTone ? (
                  <div role="status" className={`sg-result sg-result--${resultTone.tone}`}>
                    <div className="sg-result__head"><Icon name={resultTone.icon} size={15} /><b>Kết quả resync</b><span style={{flex: 1}} /><span>{result.state}</span></div>
                    <div><span>resync_id</span><IdChip value={result.resync_id} /></div><div><span>mode</span><span>{result.mode}</span></div><div><span>safe_error_code</span><span>{result.safe_error_code ?? '—'}</span></div>
                    {RESULT_NOTE[result.state] ? <p>{RESULT_NOTE[result.state]}</p> : null}
                  </div>
                ) : null}
              </div>
            </section>
          </div>
        </>
      ) : null}

      <Modal open={dialog} centered width={520} closable={false} destroyOnHidden title={null} onCancel={() => setDialog(false)}
        footer={<div className="pr-dlg__foot"><button type="button" className="dp-btn" onClick={() => setDialog(false)}>Hủy</button><button type="button" className="dp-btn dp-btn--primary" disabled={resync.isPending} onClick={() => resync.mutate()}>{resync.isPending ? 'Đang gửi…' : `Gửi ${mode}`}</button></div>}>
        <div className="pr-dlg" role="alertdialog" aria-label={`Xác nhận resync ${mode}`}>
          <span className="pr-dlg__title"><span className={`pr-dlg__icon pr-dlg__icon--${modeDef.tone}`}><Icon name={mode === 'REPAIR' ? 'tri' : mode === 'REBUILD_TEST' ? 'refresh' : 'search'} size={16} /></span><b>Xác nhận resync {mode}</b></span>
          <span className="pr-dlg__body">{modeDef.impact}</span>
          <dl className="sg-dlg"><div><dt>mode</dt><dd>{mode}</dd></div><div><dt>reason_code</dt><dd>{reason || '—'}</dd></div><div><dt>scope_key</dt><dd>{scope || 'toàn bộ tổ chức'}</dd></div><div><dt>manifest_id</dt><dd>{manifestId.trim() || '(hiện hành)'}</dd></div></dl>
          <span className="pr-muted">Lệnh có Idempotency-Key riêng; gửi lại cùng lệnh sẽ không chạy trùng.</span>
        </div>
      </Modal>
    </div>
  );
}
