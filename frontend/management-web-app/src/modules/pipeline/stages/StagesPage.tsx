import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Modal} from 'antd';
import {useEffect, useState, type ReactNode} from 'react';
import {Link} from 'react-router-dom';
import {apiRequest, COMMAND_ROLES, isApiError} from '../../../shared/api';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {failureOf} from '../overview/pipelineModel';
import {
  BUILD_INDEX_ROUTE, buildIndexSchema, describeStartFailure, distribution, formatDuration, m08PhaseIndex, M08_PHASES, minimumSelection, progressOf, readyRuns,
  runProgressOf, snapshotOf, STAGES, stageMeta, stageQueries, START_ROUTE, startReceiptSchema, TAB_BADGE, tableOf,
  type StageKey, type StageSnapshot,
} from './stagesModel';
import '../../../shared/styles/processingRuns.css';
import './stages.css';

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
  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(() => setToast(null), 3500);
    return () => clearTimeout(timer);
  }, [toast]);

  const readiness = {m05: useQuery(stageQueries.readiness(session, 'm05')), m06: useQuery(stageQueries.readiness(session, 'm06')), m07: useQuery(stageQueries.readiness(session, 'm07')), m08: useQuery(stageQueries.readiness(session, 'm08'))};
  const progress = {m05: useQuery(stageQueries.progress(session, 'm05')), m06: useQuery(stageQueries.progress(session, 'm06')), m07: useQuery(stageQueries.progress(session, 'm07'))};
  const capabilities = useQuery(queries.layer2Capabilities(session));
  const reasons = ((capabilities.data as {reason_messages_vi?: Record<string, string>} | undefined)?.reason_messages_vi) ?? {};
  const canControl = can(COMMAND_ROLES.runControl);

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
  const hint = locked ? meta.lock : !okSelection ? (tab === 'm05' ? `Chọn ít nhất ${need} nguồn sẵn sàng để bắt đầu (đang chọn ${chosen.length}).` : 'Chọn ít nhất 1 run sẵn sàng.') : !canControl ? 'Cần role OPERATOR.' : '';
  const label = busy ? `Đang chạy… ${Math.round(snap.percent)}%` : rerun ? `Chạy lại ${meta.actionLabel}` : tab === 'm05' ? `Bắt đầu Entity Resolution (${chosen.length} nguồn)` : `Bắt đầu ${meta.code}`;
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
      setToast({tone: 'ok', text: `Đã gửi lệnh · ${meta.code} · ${chosen.length} run · ${result.data.outcome ?? 'QUEUED'}`});
      void client.invalidateQueries({queryKey: ['pipeline']});
    },
    onError: error => {
      setConfirm(false);
      setToast({tone: 'error', text: isApiError(error) ? describeStartFailure(error.code, error.status, reasons) : 'Không gửi được lệnh (UNKNOWN_ERROR).'});
    },
  });
  const build = useMutation({
    mutationFn: () => apiRequest(BUILD_INDEX_ROUTE, {method: 'POST', schema: buildIndexSchema, idempotent: true}),
    onSuccess: result => {
      setToast({tone: 'ok', text: `Đã xây chỉ mục · ${result.data.chunks ?? 0} chunk${result.data.dense_configured ? ' · BM25 + dense' : ' · chỉ BM25'}`});
      void client.invalidateQueries({queryKey: ['pipeline']});
    },
    onError: error => setToast({tone: 'error', text: isApiError(error) ? describeStartFailure(error.code, error.status, reasons) : 'Không xây được chỉ mục.'}),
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
  const gridTemplate = `20px minmax(200px,1.2fr) 150px ${table.heads.map(() => 'minmax(90px,max-content)').join(' ')} 112px minmax(210px,1.2fr)`;
  const thresholds = data?.bundle?.thresholds;
  const failBelow = thresholds ? thresholds.fail_below_bp / 100 : 0;
  const passFrom = thresholds ? thresholds.pass_from_bp / 100 : 0;
  const remaining = stageProgress?.estimate?.remaining_seconds;
  const usage = model?.usage ?? {};

  return (
    <div className="sg">
      <PageHeader
        overline="L5-M03 · Pipeline Operations"
        title="Điều phối giai đoạn"
        description="Mở 4 cổng thủ công theo đúng thứ tự và theo dõi tiến độ trực tiếp. Kết quả chi tiết nằm ở nhóm “Kết quả xử lý”."
        live={<LiveIndicator updatedAt={updatedAt} refreshing={all.some(query => query.isFetching)} onRefresh={() => void client.invalidateQueries({queryKey: ['pipeline']})} />}
      />

      <div role="tablist" aria-label="Giai đoạn" className="sg-tabs">
        {STAGES.map((stage, index) => {
          const item = snapshots[index]!;
          const on = tab === stage.key;
          const badge = TAB_BADGE[item.state];
          return (
            <button key={stage.key} type="button" role="tab" aria-selected={on} className={`sg-tab${on ? ' is-on' : ''}${item.state === 'LOCKED' ? ' is-locked' : ''}`} onClick={() => setTab(stage.key)}>
              <span className="sg-tab__head">
                <span className={`sg-num sg-num--${item.state}`}>{item.state === 'LOCKED' ? <Icon name="lock" size={13} /> : item.state === 'DONE' ? <Icon name="check" size={14} strokeWidth={2.5} /> : stage.n}</span>
                <span className="sg-tab__name"><b>{stage.name}</b><i>{stage.code}</i></span>
              </span>
              <span className="sg-tab__foot"><StatusBadge code={badge.code} label={badge.label} size="sm" /><span>{item.sub}</span></span>
              {index < STAGES.length - 1 ? <span aria-hidden="true" className="sg-tab__arrow"><Icon name="arrow" size={14} /></span> : null}
            </button>
          );
        })}
      </div>

      {locked ? <div role="note" className="pr-note pr-note--neutral"><Icon name="lock" size={16} /><span><b>Giai đoạn này đang bị khóa.</b> {meta.lock}</span></div> : null}

      <section className="sg-card" aria-label="Điều kiện và chọn run">
        <div className="sg-card__head"><h2>A · Điều kiện &amp; chọn run</h2><span className="pr-muted">{meta.subtitle}</span></div>
        <div className="sg-body">
          {failure ? <NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem giai đoạn này' : failure.kind === 'error' ? 'Không tải được readiness' : `${meta.code} chưa được bật trong tiến trình hiện tại`} code={failure.code} /> : null}
          {!failure && tab === 'm05' ? <div role="note" className="pr-note pr-note--running"><Icon name="info" size={16} /><span>Chọn ít nhất <b>2 nguồn khác nhau</b> có M04 đã hoàn tất — ví dụ run MongoDB và run Google Drive — để liên kết chéo nguồn trong một lượt. <code>minimum_sources = {data?.minimum_sources ?? 2} · ready_sources = {data?.ready_sources ?? readyIds.size}</code></span></div> : null}
          {!failure && tab === 'm06' ? (
            <>
              {model && modelOn ? (
                <div className="sg-model"><span><Icon name="check" size={16} />Gemini hỗ trợ (<code>{model.mode}</code>) · <code>{model.model ?? '—'}</code>{model.requests_per_minute ? ` · ${model.requests_per_minute} lượt/phút` : ''}{model.daily_request_limit ? ` · tối đa ${model.daily_request_limit} lượt/ngày` : ''}{model.max_calls_per_step ? ` · tối đa ${model.max_calls_per_step} lượt/bước` : ''}</span>
                  {Object.keys(usage).length ? <span className="pr-muted">Các run hiện có: {usage.calls ?? 0} lượt gọi · {usage.cache_hits ?? 0} cache · {usage.skipped_budget ?? 0} bỏ qua do hạn mức · {usage.failures ?? 0} lỗi</span> : null}</div>
              ) : model ? (
                <div role="note" className="pr-note pr-note--warning"><Icon name="tri" size={16} /><span><b>M06 chạy <code>{model.mode}</code>.</b> Mô hình hỗ trợ không khả dụng (<code>{model.status}</code>) nên làm giàu ngữ nghĩa chỉ dùng quy tắc.</span></div>
              ) : null}
              <div className="sg-sub"><div className="sg-sub__title">Bindings đang áp dụng</div>
                {(data?.bindings ?? []).length === 0 ? <p className="pr-muted sg-pad">Backend chưa công bố binding nào.</p> : (data?.bindings ?? []).map(item => (
                  <div key={`${item.kind}-${item.object_id}`} className="sg-binding"><span className="pr-mono-md">{item.kind}</span><IdChip value={item.object_id} /><span className="pr-mono-md">v{item.version}</span>{item.checksum ? <IdChip value={item.checksum} /> : <span />}<StatusBadge code={item.state} size="sm" />{item.current ? <span title="current"><Icon name="check" size={15} /></span> : <span />}</div>
                ))}
              </div>
            </>
          ) : null}
          {!failure && tab === 'm07' ? (
            <div className="sg-two">
              <div className="sg-sub"><div className="sg-sub__title">Policy chunking <span className="pr-mono-md">{data?.policy ? `${data.policy.policy_id}@${data.policy.version}` : '—'}</span></div>
                {data?.policy ? <Kv rows={[
                  {k: 'input_mode', v: data.policy.input_mode}, {k: 'asset_scope', v: data.policy.asset_scope},
                  ...(data.policy.chunk ? [{k: 'min_tokens', v: data.policy.chunk.min_tokens}, {k: 'target_tokens', v: data.policy.chunk.target_tokens}, {k: 'hard_max_tokens', v: data.policy.chunk.hard_max_tokens}, {k: 'overlap_tokens', v: data.policy.chunk.overlap_tokens}] : []),
                  {k: 'tokenizer', v: data.policy.tokenizer ?? '—'}, {k: 'masking', v: data.policy.masking.join(', ') || '—'},
                ]} /> : <p className="pr-muted sg-pad">Backend chưa công bố policy chunking.</p>}
              </div>
              {data?.profiles ? [
                {title: 'A · Lexical BM25', ready: data.profiles.lexical.ready, reason: null as string | null | undefined, rows: [{k: 'execution_kind', v: data.profiles.lexical.execution_kind}, {k: 'tokenizer', v: data.profiles.lexical.tokenizer ?? '—'}, {k: 'ready', v: String(data.profiles.lexical.ready)}]},
                {title: `B · Dense ${data.profiles.dense?.model_id ?? ''}`.trim(), ready: Boolean(data.profiles.dense?.ready), reason: data.profiles.dense?.reason ?? (data.profiles.dense ? null : 'Profile dense chưa được cấu hình.'), rows: data.profiles.dense ? [{k: 'dimension', v: data.profiles.dense.dimension ?? '—'}, {k: 'device', v: data.profiles.dense.device ?? '—'}, {k: 'dtype', v: data.profiles.dense.dtype ?? '—'}, {k: 'loaded', v: String(data.profiles.dense.loaded ?? false)}] : []},
              ].map(profile => (
                <div key={profile.title} className={`sg-sub${profile.ready ? '' : ' is-warn'}`}><div className="sg-sub__title">{profile.title}<StatusBadge code={profile.ready ? 'AVAILABLE' : 'NOT_CONFIGURED'} label={profile.ready ? 'ready' : 'chưa sẵn sàng'} size="sm" /></div>
                  <Kv rows={profile.rows} />{profile.reason ? <p className="sg-reason">{profile.reason}</p> : null}</div>
              )) : null}
            </div>
          ) : null}
          {!failure && tab === 'm08' ? (
            <>
              <div className="sg-two">
                <div className="sg-sub"><div className="sg-sub__title">Quality bundle</div>
                  {data?.bundle ? <Kv rows={[{k: 'bundle_id', v: data.bundle.bundle_id}, {k: 'checksum', v: data.bundle.checksum ? <IdChip value={data.bundle.checksum} /> : '—'}, {k: 'số rule', v: data.bundle.rules.length}, {k: 'fail_below', v: `${failBelow.toFixed(2).replace('.', ',')}%`}, {k: 'pass_from', v: `${passFrom.toFixed(2).replace('.', ',')}%`}]} /> : <p className="pr-muted sg-pad">Backend chưa công bố quality bundle.</p>}
                </div>
                {thresholds ? (
                  <div className="sg-sub sg-pad"><span className="sg-sub__title">Ngưỡng cổng chất lượng ({data?.bundle?.rules.length ?? 0} rule)</span>
                    <div role="img" aria-label={`FAIL dưới ${failBelow}%, REVIEW_REQUIRED từ ${failBelow}% đến ${passFrom}%, PASS từ ${passFrom}%`} className="sg-gate">
                      <span style={{flex: failBelow}} className="sg-gate__fail">FAIL</span><span style={{flex: Math.max(passFrom - failBelow, 0)}} className="sg-gate__review">REVIEW</span><span style={{flex: Math.max(100 - passFrom, 0)}} className="sg-gate__pass">PASS</span>
                    </div>
                    <div className="sg-gate__ticks"><span>0%</span><span>fail_below {failBelow.toFixed(2).replace('.', ',')}%</span><span>pass_from {passFrom.toFixed(2).replace('.', ',')}%</span><span>100%</span></div>
                  </div>
                ) : null}
              </div>
              <div role="note" className="pr-note pr-note--warning"><Icon name="tri" size={16} /><span><b>Chạy run bản ghi (MongoDB) trước, sau đó run tài liệu.</b> Rule <code>QR-017</code> đối chiếu chéo giữa các nguồn nên cần kết quả bản ghi trước.</span></div>
            </>
          ) : null}

          {!failure ? (
            <div className="sg-tablewrap"><div style={{minWidth: 760}}>
              <div className="sg-trow sg-trow--head" style={{gridTemplateColumns: gridTemplate}}><span /><span>Nguồn</span><span>run_id</span>{table.heads.map(head => <span key={head}>{head}</span>)}<span>ready</span><span>blocking_reason</span></div>
              {table.rows.map(row => {
                const on = chosen.includes(row.runId);
                return (
                  <div key={row.runId} className={`sg-trow${on ? ' is-on' : ''}${row.ready ? '' : ' is-off'}`} style={{gridTemplateColumns: gridTemplate}}>
                    <input type="checkbox" checked={on} disabled={!row.ready || locked} onChange={() => toggle(row.runId)} aria-label={`Chọn ${row.source}`} />
                    <span className="sg-src"><span aria-hidden="true" className="pr-mono-tile">{row.source.slice(0, 2)}</span><span>{row.source}</span></span>
                    <span><IdChip value={row.runId} /></span>
                    {row.cells.map((cell, index) => <span key={index} className={cell.mono ? 'pr-mono-md' : ''}>{cell.badge ? <StatusBadge code={cell.badge.code} label={cell.badge.label} size="sm" /> : cell.text}</span>)}
                    <span><StatusBadge code={row.ready ? 'SUCCEEDED' : 'BLOCKED'} label={row.ready ? 'ready' : 'chưa sẵn sàng'} size="sm" /></span>
                    <span className={row.ready ? 'pr-dash' : 'sg-block'}>{row.reason}</span>
                  </div>
                );
              })}
              {readiness[tab].isPending ? <div className="pr-empty">Đang tải readiness…</div> : null}
              {!readiness[tab].isPending && table.rows.length === 0 ? <div className="pr-empty">Chưa có run Layer 2 nào để chọn — publish một manifest ở Layer 1 rồi chạy M01–M04 trước.</div> : null}
            </div></div>
          ) : null}
          {!failure && tab === 'm06' ? <label className="sg-check"><input type="checkbox" checked={refresh5} onChange={event => setRefresh5(event.target.checked)} />Chạy lại M05 trước <code>can_refresh_m05</code></label> : null}
        </div>
      </section>

      <section className="sg-card sg-actions" aria-label="Hành động">
        <div className="sg-actions__text"><span className="dp-overline">B · Hành động</span><span>{meta.impact({model: modelOn, dense})}</span>{hint ? <span className="sg-hint">{hint}</span> : null}</div>
        {tab === 'm07' ? <button type="button" className="dp-btn" disabled={!canControl || build.isPending || !(snap.state === 'DONE' || (stageProgress?.totals.chunks ?? 0) > 0)} onClick={() => build.mutate()}><Icon name="refresh" size={14} className={build.isPending ? 'dp-spin' : undefined} />Xây chỉ mục (build index)</button> : null}
        <button type="button" className="dp-btn dp-btn--primary" disabled={primaryOff || start.isPending} onClick={() => setConfirm(true)}><Icon name={busy ? 'refresh' : 'play'} size={14} className={busy ? 'dp-spin' : undefined} />{label}</button>
      </section>

      <section className="sg-card" aria-label="Tiến độ trực tiếp">
        <div className="sg-card__head"><h2>C · Tiến độ trực tiếp</h2>{prog ? <span className="sg-state" title="state">{prog.state}</span> : null}<span style={{flex: 1}} /></div>
        <div className="sg-body">
          <div className="sg-bar">
            <div className="sg-bar__top"><b>{Math.round(prog?.percent ?? 0)}%</b><span role="progressbar" aria-label="Tiến độ giai đoạn" aria-valuenow={Math.round(prog?.percent ?? 0)} aria-valuemin={0} aria-valuemax={100} className="sg-bar__track"><span style={{width: `${Math.min(100, prog?.percent ?? 0)}%`}} /></span></div>
            {segs.length ? <div role="img" aria-label={segs.map(([k, n]) => `${k} ${n}`).join(', ')} className="pr-steps__bar" style={{height: 10}}>{segs.map(([k, n]) => <span key={k} title={`${k}: ${n}`} className={`pr-seg pr-seg--${k === 'succeeded' ? 'done' : k === 'queued' ? 'pending' : k}`} style={{flex: `${n} 0 0`}} />)}</div> : null}
            {segs.length ? <div className="sg-legend">{segs.map(([k, n]) => <span key={k}>{k} <b>{n}</b></span>)}</div> : null}
          </div>
          <div className="sg-stats">
            <div><span>Ước tính còn lại</span><b>{busy && remaining != null ? `~${formatDuration(remaining)}` : busy ? '—' : snap.state === 'DONE' ? '0:00' : '—'}</b></div>
            <div><span>Tốc độ</span><b>{stageProgress?.estimate?.records_per_minute ? `${stageProgress.estimate.records_per_minute.toLocaleString('vi-VN')} ${meta.unit}` : '—'}</b></div>
            <div><span>Bước đã xong</span><b>{counts ? `${counts.succeeded}/${counts.steps}` : '—'}</b></div>
          </div>

          {tab === 'm05' ? <div className="sg-sub"><div className="sg-sub__title">Tổng hợp M05{stageProgress?.workload_total != null ? ` · workload ${stageProgress.workload_total.toLocaleString('vi-VN')}` : ''}</div>
            <div className="sg-totals">{totals.map(([k, v]) => <div key={k}><b>{v == null ? '—' : v.toLocaleString('vi-VN')}</b><span>{k}</span></div>)}</div>
            {runProg.some(item => item.note.startsWith('xếp hàng')) ? <span className="pr-muted sg-pad"><code>queued_behind_other_sources</code> — đang xếp hàng sau nguồn khác.</span> : null}
            <span className="pr-muted sg-pad">M05 chạy trên 1 worker duy nhất (blocking index toàn tổ chức) — các nguồn chạy tuần tự.</span></div> : null}
          {tab === 'm06' && stageProgress ? <div className="sg-three">{([['artifacts_by_kind', stageProgress.artifacts_by_kind], ['artifacts_by_disposition', stageProgress.artifacts_by_disposition], ['artifacts_by_tier', stageProgress.artifacts_by_tier]] as const).map(([title, values]) => (
            <div key={title} className="sg-sub"><div className="sg-sub__title">{title}</div>{distribution(values).map(item => <div key={item.key} className="sg-dist"><span>{item.key}</span><span><span style={{width: `${item.width}%`}} /></span><b>{item.n.toLocaleString('vi-VN')}</b></div>)}{distribution(values).length === 0 ? <p className="pr-muted sg-pad">Chưa có artifact.</p> : null}</div>
          ))}</div> : null}
          {tab === 'm07' && stageProgress ? <div className="sg-sub"><div className="sg-totals">{Object.entries(stageProgress.totals).map(([k, v]) => <div key={k}><b>{v == null ? '—' : v.toLocaleString('vi-VN')}</b><span>{k}</span></div>)}</div>
            <div className="sg-sets"><div className="sg-sets__row sg-sets__row--head"><span>embedding_set</span><span>vector_count</span><span>dimension</span><span>sealed_at</span></div>
              {Object.entries(stageProgress.embedding_sets).map(([k, item]) => <div key={k} className="sg-sets__row"><span className="pr-mono-md">{k}</span><span>{item.vector_count.toLocaleString('vi-VN')}</span><span>{item.dimension || '—'}</span><span>{item.sealed_at ?? 'chưa niêm phong'}</span></div>)}
              {Object.keys(stageProgress.embedding_sets).length === 0 ? <div className="pr-empty">Chưa có embedding set — bấm "Xây chỉ mục" sau khi M07 hoàn tất.</div> : null}</div></div> : null}
          {tab === 'm08' ? <div className="sg-sub"><div className="sg-sub__title">Các pha M08{phaseIndex != null ? ` · ${Math.min(phaseIndex, 9)}/9 pha` : ''}</div>
            <div className="sg-phases">{M08_PHASES.map(([code, text], index) => {
              const done = phaseIndex != null && index < phaseIndex;
              const current = phaseIndex != null && index === phaseIndex && phaseIndex < M08_PHASES.length;
              return <div key={code} className={`sg-phase${done ? ' is-done' : current ? ' is-cur' : ''}`}><span><Icon name={(done ? 'check' : current ? 'refresh' : 'minus') as IconName} size={12} strokeWidth={2.5} /></span><b>{text}</b><i>{code}</i></div>;
            })}</div>
            {(data?.items ?? []).filter(item => item.evaluation).map(item => (
              <div key={item.run_id} className="sg-gaterow"><span>Cổng chất lượng · {item.source_display_name ?? item.run_id.slice(0, 8)}</span><StatusBadge code={item.evaluation!.gate === 'PASS' ? 'SUCCEEDED' : item.evaluation!.gate === 'FAIL' ? 'FAILED' : 'REVIEW_REQUIRED'} label={item.evaluation!.gate} size="sm" /><span className="pr-mono-md">{item.evaluation!.content_score_bp == null ? '—' : `${(item.evaluation!.content_score_bp / 100).toFixed(2).replace('.', ',')}%`}</span><span style={{flex: 1}} /><Link to="/quality">Xem báo cáo<Icon name="arrow" size={14} /></Link></div>
            ))}</div> : null}

          <div className="sg-sub"><div className="sg-sub__title">Từng run</div>
            {runProg.map(item => (
              <div key={item.runId} className="sg-run">
                <div className="sg-run__top"><b>{item.source}</b><span role="progressbar" aria-label={`Tiến độ ${item.source}`} aria-valuenow={Math.round(item.percent)} aria-valuemin={0} aria-valuemax={100} className="sg-bar__track"><span style={{width: `${Math.min(100, item.percent)}%`}} /></span><span className="pr-mono-md">{Math.round(item.percent)}%</span><span className="pr-muted">{item.note}</span></div>
                {item.running.length ? <div className="pr-mods">{item.running.slice(0, 4).map(text => <span key={text} className="pr-mod"><span aria-hidden="true" className="pr-pulse" />{text}</span>)}</div> : null}
                {item.failed.slice(0, 3).map(fail => <div key={`${fail.code}-${fail.message}`} role="alert" className="sg-err"><Icon name="alert" size={14} /><div><code>{fail.code}</code><span>{fail.message}</span></div></div>)}
              </div>
            ))}
            {runProg.length === 0 ? <p className="pr-muted sg-pad">{chosen.length ? 'Chưa có tiến độ — bấm bắt đầu để chạy.' : 'Chưa chọn run nào.'}</p> : null}
          </div>
        </div>
      </section>

      <Modal open={confirm} centered width={520} closable={false} destroyOnHidden title={null} onCancel={() => setConfirm(false)}
        footer={<div className="pr-dlg__foot"><button type="button" className="dp-btn" onClick={() => setConfirm(false)}>Hủy</button><button type="button" className="dp-btn dp-btn--primary" disabled={start.isPending} onClick={() => start.mutate()}>{start.isPending ? 'Đang gửi…' : rerun ? 'Chạy lại' : 'Bắt đầu'}</button></div>}>
        <div className="pr-dlg" role="alertdialog" aria-label={`${rerun ? 'Chạy lại' : 'Bắt đầu'} ${meta.name}?`}>
          <span className="pr-dlg__title"><span className="pr-dlg__icon pr-dlg__icon--warning"><Icon name={rerun ? 'refresh' : 'play'} size={16} /></span><b>{rerun ? 'Chạy lại' : 'Bắt đầu'} {meta.name}?</b></span>
          <span className="pr-dlg__body">{meta.impact({model: modelOn, dense})}</span>
          <ul className="sg-list">{chosen.map(id => <li key={id}>{sourceName(id)} · <code>{id.slice(0, 4)}…{id.slice(-4)}</code></li>)}</ul>
          {tab === 'm06' && refresh5 ? <div role="note" className="pr-note pr-note--warning"><Icon name="tri" size={16} /><span>Entity Resolution (M05) sẽ được chạy lại trước khi làm giàu ngữ nghĩa.</span></div> : null}
          {rerun ? <div role="note" className="pr-note pr-note--warning"><Icon name="tri" size={16} /><span>Chạy lại sẽ ghi đè kết quả hiện tại; các giai đoạn phía sau đã hoàn tất cần được chạy lại sau đó.</span></div> : null}
        </div>
      </Modal>
      {toast ? <div role="status" className={`pr-toast${toast.tone === 'error' ? ' is-error' : ''}`}><Icon name={toast.tone === 'error' ? 'alert' : 'check'} size={14} />{toast.text}</div> : null}
    </div>
  );
}
