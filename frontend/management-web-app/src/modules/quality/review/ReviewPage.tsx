import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {useState, type KeyboardEvent} from 'react';
import {Link} from 'react-router-dom';
import {isApiError} from '../../../shared/api';
import {COMMAND_ROLES} from '../../../shared/api/session';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {PageHeader} from '../../../shared/ui/PageHeader';
import {useSession} from '../../../shared/api/SessionProvider';
import {failureOf} from '../../../shared/api/failure';
import {
  decideItem, decidePair, ERROR_VI, fmt, highlightQuote, isMerge, isPending, ITEM_STATE, itemLabel, itemOpen, itemTitle, matchedLabel, monogram, PAIR_STATUS, pairTitle, pctBp, quoteOf,
  reasonText, reconcileItem, REASON_VI, reviewQueries, searchItems, searchPairs, sideTitle, STALE_CODES, STATUS_TONE, timeText, valueJson, valueShort,
  type Queue, type ReviewItem, type ReviewPair,
} from './reviewModel';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/quality.css';
import './review.css';
import {useAutoDismiss} from '../../../shared/ui/useAutoDismiss';
import {readDayCount, scopedKey, writeDayCount} from '../../../shared/preferences/localStore';

function StatusChip({status}: {status: string}) {
  const meta = STATUS_TONE[status] ?? {tone: 'neutral', icon: 'check' as const};
  return <span className={`rv-st rv-st--${meta.tone}`} title="trạng thái"><Icon name={meta.icon} size={10} />{status}</span>;
}

function Side({side, label}: {side: ReviewPair['sides'][number]; label: string}) {
  const member = side.member;
  const mention = member.mention;
  const values = Object.entries(member.values);
  return (
    <div className="rv-side">
      <div className="rv-side__head"><span>{label}</span><span className="pr-mono-tile" aria-hidden="true">{monogram(member.source_display_name)}</span><b>{member.asset_display_name ?? member.source_display_name ?? '—'}</b></div>
      {mention ? <div className="rv-doc"><span>document_name <b>{mention.document_name ?? '—'}</b> · reading_order <b>{mention.reading_order ?? '—'}</b></span>{mention.text ? <blockquote>“{mention.text}”</blockquote> : null}</div> : null}
      {values.map(([key, value]) => <div key={key} className="rv-kvrow"><span>{key}</span><span>{value}</span><span className={member.states[key] && member.states[key] !== 'VALID' ? 'is-warn' : undefined}>{member.states[key] ?? 'VALID'}</span></div>)}
      <div className="rv-ent"><Icon name="network" size={14} /><span><b>{side.entity?.title || 'Chưa gắn thực thể'}</b><i>thực thể hiện tại · {side.entity?.entity_type ?? member.entity_type}{side.entity ? ` · v${side.entity.version}` : ''}</i></span></div>
    </div>
  );
}

export function ReviewPage() {
  const {session, can} = useSession();
  const client = useQueryClient();
  const [queue, setQueue] = useState<Queue>('m05');
  const [filter, setFilter] = useState('');
  const [search, setSearch] = useState('');
  const [picked, setPicked] = useState('');
  const [note, setNote] = useState('');
  const [err, setErr] = useState('');
  const [staleCode, setStaleCode] = useState('');
  const [evOpen, setEvOpen] = useState(true);
  const todayKey = scopedKey('review-today.v1', session.organizationId, session.principalId);
  const [today, setToday] = useState(() => readDayCount(todayKey));
  const [toast, setToast] = useState('');
  useAutoDismiss(toast, setToast, '');
  const m05 = queue === 'm05';

  const pairsQuery = useQuery({...reviewQueries.pairs(session, m05 ? filter : ''), enabled: m05});
  const itemsQuery = useQuery({...reviewQueries.items(session, m05 ? '' : filter), enabled: !m05});
  const countsQuery = useQuery({...reviewQueries.items(session, ''), enabled: m05});
  const pairCountsQuery = useQuery({...reviewQueries.pairs(session, ''), enabled: !m05});
  const activeQuery = m05 ? pairsQuery : itemsQuery;
  const failure = failureOf(activeQuery.error);
  const pairs = searchPairs(pairsQuery.data?.items ?? [], search);
  const items = searchItems(itemsQuery.data?.items ?? [], search);
  const list: {id: string}[] = m05 ? pairs.map(pair => ({id: pair.review_requirement_id})) : items.map(item => ({id: item.requirement_id}));
  const curId = list.find(entry => entry.id === picked)?.id ?? list[0]?.id ?? '';
  const pair = m05 ? pairs.find(entry => entry.review_requirement_id === curId) : undefined;
  const item = m05 ? undefined : items.find(entry => entry.requirement_id === curId);
  const detailQuery = useQuery({...reviewQueries.detail(session, item?.requirement_id ?? ''), enabled: Boolean(item)});
  const allowed = can(COMMAND_ROLES.m05ReviewDecision) || can(COMMAND_ROLES.m08ReviewDecision);
  const canDecide = can(m05 ? COMMAND_ROLES.m05ReviewDecision : COMMAND_ROLES.m08ReviewDecision);
  const decided = m05 ? Boolean(pair && !isPending(pair)) : Boolean(item && !itemOpen(item));
  const approveOff = Boolean(pair && isMerge(pair));
  const openCount = (itemsQuery.data ?? countsQuery.data)?.counts.OPEN ?? 0;
  const decidedCount = (itemsQuery.data ?? countsQuery.data)?.counts.DECIDED ?? 0;
  const pairCounts = (pairsQuery.data ?? pairCountsQuery.data)?.counts ?? {};
  const pendingPairs = pairCounts.PENDING ?? 0;

  const move = (delta: number) => {
    if (!list.length) return;
    const at = Math.max(0, list.findIndex(entry => entry.id === curId));
    setPicked(list[Math.max(0, Math.min(list.length - 1, at + delta))]!.id); setNote(''); setErr('');
  };
  const say = (text: string) => setToast(text);
  const mutation = useMutation({
    mutationFn: ({action}: {action: 'APPROVE' | 'REJECT'}) => (m05 ? decidePair(curId, action, note) : decideItem(curId, action, note)),
    onSuccess: (_result, {action}) => {
      setNote(''); setErr(''); setToday(count => { writeDayCount(todayKey, count + 1); return count + 1; });
      say(`${action === 'APPROVE' ? 'Đã chấp nhận' : 'Đã bác bỏ'} · ghi nhận lúc ${new Date().toLocaleTimeString('vi-VN', {hour: '2-digit', minute: '2-digit'})}`);
      void client.invalidateQueries({queryKey: ['quality', 'review']});
    },
    onError: error => {
      const code = isApiError(error) ? error.code : 'UNKNOWN_ERROR';
      if (STALE_CODES.has(code)) setStaleCode(code); else setErr(isApiError(error) ? `${error.message} (${code})` : 'Không gửi được quyết định (UNKNOWN_ERROR).');
    },
  });
  const reconcile = useMutation({
    mutationFn: () => reconcileItem(curId),
    onSuccess: () => { say('Đã gửi lệnh đối soát lại'); void client.invalidateQueries({queryKey: ['quality', 'review']}); },
    onError: error => say(isApiError(error) ? `Không đối soát được (${error.code})` : 'Không đối soát được.'),
  });
  const decide = (action: 'APPROVE' | 'REJECT') => {
    if (!curId || decided || mutation.isPending || !canDecide) return;
    if (staleCode) { say('Mục đã thay đổi — tải lại danh sách trước'); return; }
    if (action === 'APPROVE' && approveOff) { setErr('Loại cặp này chỉ có thể từ chối.'); return; }
    if (!note.trim()) { setErr(`Nhập ${m05 ? 'ghi chú' : 'lý do'} trước khi gửi.`); return; }
    mutation.mutate({action});
  };
  const reload = () => { setStaleCode(''); setPicked(''); say('Đã tải lại danh sách'); void client.invalidateQueries({queryKey: ['quality', 'review']}); };
  const onKey = (event: KeyboardEvent<HTMLDivElement>) => {
    const tag = (event.target as HTMLElement).tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || event.metaKey || event.ctrlKey || event.altKey) return;
    const key = event.key.toLowerCase();
    if (key === 'j') move(1); else if (key === 'k') move(-1); else if (key === 'a') decide('APPROVE'); else if (key === 'r') decide('REJECT'); else if (key === 'e') setEvOpen(!evOpen);
  };
  const switchQueue = (next: Queue) => { setQueue(next); setFilter(''); setPicked(''); setNote(''); setErr(''); setStaleCode(''); };

  return (
    <div className="en rv" onKeyDown={onKey}>
      <PageHeader overline="L5-M05 · Data Quality & Review" title="Review Workspace" />

      {!allowed ? (
        <section className="en-card qd-empty"><Icon name="lock" size={26} /><b>Bạn không có quyền duyệt</b><span>Phiên hiện tại thiếu role <code>REVIEWER</code> nên không thể xem hay quyết định các mục review. Liên hệ quản trị viên để được cấp quyền, hoặc đổi Roles ở trang Thiết lập.</span>
          <Link className="dp-btn dp-btn--primary" to="/settings">Mở Thiết lập<Icon name="arrow" size={14} /></Link></section>
      ) : (
        <>
          <div className="rv-bar">
            <div role="radiogroup" aria-label="Hàng đợi" className="pr-seg-ctl">
              <button type="button" role="radio" aria-checked={m05} className={m05 ? 'is-on' : undefined} onClick={() => switchQueue('m05')}>Liên kết thực thể (M05)<span>{fmt(pendingPairs)}</span></button>
              <button type="button" role="radio" aria-checked={!m05} className={!m05 ? 'is-on' : undefined} onClick={() => switchQueue('m08')}>Kết quả ngữ nghĩa (M08/M06)<span>{fmt(openCount)}</span></button>
            </div>
            <select className="sm-select" aria-label="Trạng thái" value={filter} onChange={event => { setFilter(event.target.value); setPicked(''); }}>
              {(m05 ? PAIR_STATUS : ITEM_STATE).map(value => <option key={value} value={value}>{value || 'Mọi trạng thái'}</option>)}
            </select>
            <label className="pr-search"><Icon name="search" size={14} /><input aria-label="Tìm" placeholder="Tìm trong hàng đợi…" value={search} onChange={event => { setSearch(event.target.value); setPicked(''); }} /></label>
            <span className="rv-keys"><span><kbd>J / K</kbd>chuyển mục</span><span><kbd>A</kbd>chấp nhận</span><span><kbd>R</kbd>bác bỏ</span><span><kbd>E</kbd>bằng chứng</span></span>
          </div>
          {!m05 ? <div role="note" className="pr-note pr-note--running"><Icon name="info" size={16} /><span><b>Đã quyết định {fmt(decidedCount)}/{fmt(openCount + decidedCount)}</b> · cần chạy lại M08 để phát hành vào manifest kế tiếp.</span><Link className="dp-btn dp-btn--sm pr-push" to="/pipeline/stages">Chạy lại M08<Icon name="arrow" size={13} /></Link></div> : null}
          {staleCode ? <div role="alert" className="pr-note pr-note--warning"><Icon name="alert" size={16} /><span><code>{staleCode}</code> {ERROR_VI[staleCode]}</span><button type="button" className="dp-btn dp-btn--sm pr-push" onClick={reload}>Tải lại danh sách</button></div> : null}
          {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem hàng đợi' : failure.kind === 'error' ? 'Không tải được hàng đợi review' : m05 ? 'Entity Resolution chưa bật' : 'Quality Review (M08) chưa bật'} code={failure.code} /><button type="button" className="dp-btn" onClick={() => void activeQuery.refetch()}>Thử lại</button></section> : null}

          <div className="rv-grid">
            <aside className="en-card rv-list" aria-label="Danh sách">
              <div className="rv-list__scroll">
                {m05 ? pairs.map(entry => (
                  <div key={entry.review_requirement_id} role="button" tabIndex={0} aria-pressed={entry.review_requirement_id === curId} className={`rv-li${entry.review_requirement_id === curId ? ' is-on' : ''}`}
                    onClick={() => { setPicked(entry.review_requirement_id); setNote(''); setErr(''); }} onKeyDown={event => { if (event.key === 'Enter') setPicked(entry.review_requirement_id); }}>
                    <span className="rv-li__top"><b>{pairTitle(entry)}</b><StatusChip status={entry.status} /></span>
                    <span className="rv-li__sub">{entry.sides.map(sideTitle).join(' ↔ ')}</span>
                    <span className="rv-chips">{entry.reason_codes.map(code => <span key={code}>{code}</span>)}</span>
                    <span className="rv-mono">{entry.review_requirement_id.slice(0, 12)}…</span>
                  </div>
                )) : items.map(entry => (
                  <div key={entry.requirement_id} role="button" tabIndex={0} aria-pressed={entry.requirement_id === curId} className={`rv-li${entry.requirement_id === curId ? ' is-on' : ''}`}
                    onClick={() => { setPicked(entry.requirement_id); setNote(''); setErr(''); }} onKeyDown={event => { if (event.key === 'Enter') setPicked(entry.requirement_id); }}>
                    <span className="rv-li__top"><b>{itemLabel(entry)}</b><StatusChip status={itemOpen(entry) ? 'OPEN' : (entry.action === 'APPROVE' ? 'APPROVED' : 'REJECTED')} /></span>
                    <span className="rv-li__sub">{entry.display_name ?? entry.asset_id}</span>
                    <span className="rv-chips">{(entry.processors?.length ? entry.processors : ['RULE']).map(code => <span key={code} className={code === 'MODEL' ? 'is-model' : undefined}>{code}</span>)}<span>{itemTitle(entry)}</span></span>
                    <span className="rv-mono">{entry.requirement_id.slice(0, 12)}…</span>
                    <span className="rv-scores"><span>quyết định <b>{pctBp(entry.decision_score_bp)}</b></span><span>bằng chứng <b>{pctBp(entry.support_coverage_bp)}</b></span>{entry.action ? <span>{entry.effect_state ?? '—'}</span> : null}</span>
                  </div>
                ))}
                {!activeQuery.isPending && !failure && list.length === 0 ? <div className="rv-empty"><Icon name="check" size={22} /><b>Không còn mục nào cần duyệt</b></div> : null}
                {activeQuery.isPending ? <div className="dp-skeleton" style={{height: 160, margin: 12}} /> : null}
              </div>
              <div className="en-foot">Hiển thị {list.length} / {fmt(m05 ? pairsQuery.data?.total : itemsQuery.data?.total)}</div>
            </aside>

            <section className="en-card rv-evidence" aria-label="Bằng chứng">
              {!curId ? <div className="rv-empty">Chọn một mục để xem bằng chứng</div> : null}
              {pair ? (
                <div className="rv-pad">
                  <div className="rv-title"><b>{pairTitle(pair)}</b><span style={{flex: 1}} />{pair.reason_codes.map(code => <span key={code} className="rv-chip" title={reasonText(code)}>{code}</span>)}</div>
                  <div className="rv-pair">
                    {pair.sides[0] ? <Side side={pair.sides[0]} label="BÊN A" /> : null}
                    <div className="rv-matched">{pair.matched.map((match, index) => <div key={index}><span><b>{matchedLabel(match.left_role, match.right_role)}</b><i>= {match.value}</i></span></div>)}
                      {pair.matched.length === 0 ? <span className="pr-muted">Không có giá trị khớp tất định</span> : null}</div>
                    {pair.sides[1] ? <Side side={pair.sides[1]} label="BÊN B" /> : null}
                  </div>
                  {evOpen ? <div className="rv-facts"><div className="qd-lbl">Bằng chứng liên kết</div>{[['status', pair.status], ['candidate_kind', pair.candidate_kind ?? '—'], ['reason_codes', pair.reason_codes.join(', ') || '—'], ['requirement_count', String(pair.requirement_count ?? 1)]].map(([key, value]) => <div key={key}><span>{key}</span><span>{value}</span></div>)}</div> : null}
                </div>
              ) : null}
              {item ? (
                <div className="rv-pad">
                  <div className="rv-title"><b>{itemLabel(item)}</b><span className="pr-muted">Rút ra từ: {item.display_name ?? item.asset_id}</span><span style={{flex: 1}} />
                    {(item.processors?.length ? item.processors : ['RULE']).map(code => <span key={code} className="rv-chip">{code}</span>)}<span className="rv-chip">{itemTitle(item)}</span></div>
                  <div><div className="qd-lbl">Giá trị</div><div className="rv-value"><div>{valueShort(item.value)}</div>{valueJson(item.value) ? <pre>{valueJson(item.value)}</pre> : null}</div></div>
                  {quoteOf(item) ? <div><div className="qd-lbl">Trích dẫn của mô hình</div><blockquote className="rv-quote">“{quoteOf(item)}”</blockquote></div> : null}
                  <div className="rv-stats"><div><b>{pctBp(item.decision_score_bp)}</b><span>decision_score</span></div><div><b>{pctBp(item.support_coverage_bp)}</b><span>support_coverage</span></div><div><b>{fmt(item.reason_codes.length)}</b><span>reason_codes</span></div></div>
                  <div><div className="qd-lbl">Vì sao cần duyệt</div>{item.reason_codes.map(code => <div key={code} className="rv-reason"><Icon name="info" size={14} /><span><code>{code}</code><span>{REASON_VI[code] ?? 'Không có mô tả cho mã này.'}</span></span></div>)}</div>
                  {evOpen ? (
                    <div className="rv-facts"><div className="qd-lbl">Dòng bằng chứng từ M04</div>
                      {detailQuery.isPending ? <div className="dp-skeleton" style={{height: 60}} /> : null}
                      {(detailQuery.data?.evidence ?? []).map((line, index) => (
                        <div key={`${line.object_id}-${index}`} className="rv-line"><span>#{line.reading_order ?? '—'}</span>
                          <span>{line.text ? highlightQuote(line.text, quoteOf(item)).map((part, at) => part.hit ? <mark key={at}>{part.t}</mark> : <span key={at}>{part.t}</span>) : <i className="pr-muted">{line.kind ?? 'evidence'} · không có văn bản</i>}</span>
                          <span>{line.support_role ?? '—'}</span></div>
                      ))}
                      {detailQuery.isSuccess && detailQuery.data.evidence.length === 0 ? <span className="pr-muted">Không có dòng bằng chứng.</span> : null}
                    </div>
                  ) : null}
                </div>
              ) : null}
            </section>

            <aside className="en-card rv-decide" aria-label="Quyết định">
              <div className="rv-today"><span>Hôm nay bạn đã duyệt <b>{today}</b> mục <i>(đếm trên trình duyệt này)</i></span></div>
              <div className="rv-decide__body">
                {!curId ? <span className="pr-muted">Chưa chọn mục nào.</span> : null}
                {curId && decided ? (
                  <div className="rv-done">
                    <span className="rv-done__top"><b>Đã quyết định</b><StatusChip status={m05 ? (pair?.status ?? 'DECIDED') : (item?.action === 'APPROVE' ? 'APPROVED' : 'REJECTED')} /></span>
                    <div className="rv-facts">{(m05
                      ? [['action', pair?.decision?.action ?? '—'], ['requirements', String(pair?.requirement_count ?? 1)]]
                      : [['effect_state', item?.effect_state ?? '—'], ['receipt_state', item?.receipt_state ?? '—'], ['result_artifact_id', item?.result_artifact_id ?? '—']]).map(([key, value]) => <div key={key}><span>{key}</span><span>{value}</span></div>)}</div>
                    <div className="rv-note"><span>ghi chú · {(m05 ? pair?.decision?.actor_id : item?.actor_id) ?? '—'} · {timeText(m05 ? pair?.decision?.decided_at : item?.decided_at)}</span>{(m05 ? pair?.decision?.note : item?.reason) || '—'}</div>
                    <span className="rv-lock"><Icon name="lock" size={12} />Quyết định là bất biến — không thể sửa.</span>
                    {!m05 && item?.effect_state === 'FAILED' ? <div className="rv-reconcile"><span>M06 chưa áp dụng được quyết định này (<code>effect_state = FAILED</code>).</span>
                      <button type="button" className="dp-btn dp-btn--sm" disabled={reconcile.isPending || !can(COMMAND_ROLES.m08ReviewReconcile)} onClick={() => reconcile.mutate()}><Icon name="refresh" size={13} />Đối soát lại (reconcile)</button></div> : null}
                    {m05 && pair?.decision?.relation_id ? <span className="rv-mono">relation_id <IdChip value={pair.decision.relation_id} /></span> : null}
                  </div>
                ) : null}
                {curId && !decided ? (
                  <div className="rv-form">
                    {approveOff ? <div role="note" className="pr-note pr-note--running"><Icon name="info" size={14} />Duyệt gộp hai thực thể chưa được hỗ trợ — với loại cặp này chỉ có thể từ chối.</div> : null}
                    {!canDecide ? <div role="note" className="pr-note pr-note--warning"><Icon name="lock" size={14} />Role hiện tại không được quyết định hàng đợi này.</div> : null}
                    <label><span>{m05 ? 'Ghi chú' : 'Lý do'} <b aria-hidden="true">*</b></span>
                      <textarea rows={4} aria-label={m05 ? 'Ghi chú' : 'Lý do'} value={note} placeholder={m05 ? 'Ghi chú cho quyết định (bắt buộc)' : 'Nêu lý do chấp nhận hoặc bác bỏ (bắt buộc)'} onChange={event => { setNote(event.target.value); setErr(''); }} className={err ? 'is-bad' : undefined} /></label>
                    {err ? <span className="rv-err" role="alert">{err}</span> : null}
                    <button type="button" className="dp-btn dp-btn--primary" aria-disabled={approveOff || !canDecide} disabled={mutation.isPending || approveOff || !canDecide} onClick={() => decide('APPROVE')}><Icon name="check" size={14} />{m05 ? 'APPROVE' : 'Chấp nhận kết quả này'}<kbd>A</kbd></button>
                    <button type="button" className="dp-btn rv-reject" disabled={mutation.isPending || !canDecide} onClick={() => decide('REJECT')}><Icon name="x" size={14} />{m05 ? 'REJECT' : 'Bác bỏ kết quả này'}<kbd>R</kbd></button>
                    <span className="pr-muted">{m05 ? 'Quyết định áp dụng cho cặp này và không thể sửa sau khi gửi.' : 'Chỉ ảnh hưởng kết quả này, không ảnh hưởng tệp hoặc kết quả khác.'}</span>
                  </div>
                ) : null}
              </div>
            </aside>
          </div>
        </>
      )}
      {toast ? <div role="status" className="pr-toast"><Icon name="check" size={14} />{toast}<button type="button" className="dp-btn dp-btn--sm" onClick={() => setToast('')}>Đóng</button></div> : null}
    </div>
  );
}

export type {ReviewItem};
