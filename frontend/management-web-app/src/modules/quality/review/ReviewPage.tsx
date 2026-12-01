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
  decideItem, decidePair, ERROR_VI, fmt, highlightQuote, isMerge, isPending, ITEM_STATE, itemLabel, itemOpen, itemTitle, matchedLabel, monogram, PAIR_STATUS, pairHeading, pairTitle, pctBp, quoteOf,
  reasonText, reconcileItem, REASON_VI, reviewQueries, roleLabel, searchItems, searchPairs, sideTitle, STALE_CODES, STATUS_TONE, STATUS_VI, timeText, valueJson, valueShort,
  type Queue, type ReviewItem, type ReviewPair,
} from './review.model';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processing-runs.css';
import '../../../shared/styles/entities.css';
import '../../../shared/styles/quality.css';
import './review.css';
import {PublishPanel} from './PublishPanel';
import {useAutoDismiss} from '../../../shared/ui/useAutoDismiss';
import {readDayCount, scopedKey, writeDayCount} from '../../../shared/preferences/localStore';

function StatusChip({status}: {status: string}) {
  const meta = STATUS_TONE[status] ?? {tone: 'neutral', icon: 'check' as const};
  return <span className={`rv-st rv-st--${meta.tone}`} title={`status: ${status}`}><Icon name={meta.icon} size={10} />{STATUS_VI[status] ?? status}</span>;
}

function Side({side, label}: {side: ReviewPair['sides'][number]; label: string}) {
  const member = side.member;
  const mention = member.mention;
  const values = Object.entries(member.values);
  return (
    <div className="rv-side">
      <div className="rv-side__head"><span className="rv-side__tag">{label}</span><span className="pr-mono-tile" aria-hidden="true">{monogram(member.source_display_name)}</span>
        <span className="rv-side__name"><b title={member.asset_display_name ?? undefined}>{member.asset_display_name ?? member.source_display_name ?? '—'}</b>{member.asset_display_name && member.source_display_name ? <i>{member.source_display_name}</i> : null}</span></div>
      {mention ? <div className="rv-doc"><span>Document <b>{mention.document_name ?? '—'}</b> · line <b>{mention.reading_order ?? '—'}</b></span>{mention.text ? <blockquote>“{mention.text}”</blockquote> : null}</div> : null}
      {values.length ? <dl className="rv-kv">{values.map(([key, value]) => {
        const state = member.states[key];
        return <div key={key}><dt title={key}>{roleLabel(key, member.entity_type)}</dt><dd>{value}{state && state !== 'VALID' ? <span className="rv-kv__warn" title={state}><Icon name="tri" size={11} />{state}</span> : null}</dd></div>;
      })}</dl> : null}
      <div className="rv-ent"><Icon name="network" size={14} /><span><b>{side.entity?.title || 'No entity attached'}</b><i>current entity · {side.entity?.entity_type ?? member.entity_type}{side.entity ? ` · v${side.entity.version}` : ''}</i></span></div>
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
  const [noteOpen, setNoteOpen] = useState(false);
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
    setPicked(list[Math.max(0, Math.min(list.length - 1, at + delta))]!.id); setNote(''); setErr(''); setNoteOpen(false);
  };
  const pick = (id: string) => { setPicked(id); setNote(''); setErr(''); setNoteOpen(false); };
  const say = (text: string) => setToast(text);
  const mutation = useMutation({
    mutationFn: ({action}: {action: 'APPROVE' | 'REJECT'}) => (m05 ? decidePair(curId, action, note) : decideItem(curId, action, note)),
    onSuccess: (_result, {action}) => {
      setNote(''); setErr(''); setNoteOpen(false); setToday(count => { writeDayCount(todayKey, count + 1); return count + 1; });
      say(`${action === 'APPROVE' ? 'Accepted' : 'Rejected'} · recorded at ${new Date().toLocaleTimeString('en-GB', {hour: '2-digit', minute: '2-digit'})}`);
      void client.invalidateQueries({queryKey: ['quality', 'review']});
    },
    onError: error => {
      const code = isApiError(error) ? error.code : 'UNKNOWN_ERROR';
      if (STALE_CODES.has(code)) setStaleCode(code); else setErr(isApiError(error) ? `${error.message} (${code})` : 'Could not send the decision (UNKNOWN_ERROR).');
    },
  });
  const reconcile = useMutation({
    mutationFn: () => reconcileItem(curId),
    onSuccess: () => { say('Reconcile command sent'); void client.invalidateQueries({queryKey: ['quality', 'review']}); },
    onError: error => say(isApiError(error) ? `Could not reconcile (${error.code})` : 'Could not reconcile.'),
  });
  const decide = (action: 'APPROVE' | 'REJECT') => {
    if (!curId || decided || mutation.isPending || !canDecide) return;
    if (staleCode) { say('Item changed — reload the list first'); return; }
    if (action === 'APPROVE' && approveOff) { setErr('This pair type can only be rejected.'); return; }
    if (!note.trim()) { setNoteOpen(true); setErr(`Enter ${m05 ? 'a note' : 'a reason'} before submitting.`); return; }
    mutation.mutate({action});
  };
  const reload = () => { setStaleCode(''); setPicked(''); say('List reloaded'); void client.invalidateQueries({queryKey: ['quality', 'review']}); };
  const onKey = (event: KeyboardEvent<HTMLDivElement>) => {
    const tag = (event.target as HTMLElement).tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || event.metaKey || event.ctrlKey || event.altKey) return;
    const key = event.key.toLowerCase();
    if (key === 'j') move(1); else if (key === 'k') move(-1); else if (key === 'a') decide('APPROVE'); else if (key === 'r') decide('REJECT'); else if (key === 'e') setEvOpen(!evOpen);
  };
  const switchQueue = (next: Queue) => { setQueue(next); setFilter(''); setPicked(''); setNote(''); setErr(''); setStaleCode(''); setNoteOpen(false); };
  const noteLabel = m05 ? 'Note' : 'Reason';

  return (
    <div className="en rv" onKeyDown={onKey}>
      <PageHeader title="Review Workspace" />

      {!allowed ? (
        <section className="en-card qd-empty"><Icon name="lock" size={26} /><b>You are not authorized to review</b><span>The current session lacks the role <code>REVIEWER</code> so it cannot view or decide review items. Ask an administrator for access, or change Roles in Settings.</span>
          <Link className="dp-btn dp-btn--primary" to="/settings">Open Settings<Icon name="arrow" size={14} /></Link></section>
      ) : (
        <>
          <div className="rv-bar">
            <div role="radiogroup" aria-label="Queue" className="pr-seg-ctl">
              <button type="button" role="radio" aria-checked={m05} className={m05 ? 'is-on' : undefined} onClick={() => switchQueue('m05')}>Entity resolution<span>{fmt(pendingPairs)}</span></button>
              <button type="button" role="radio" aria-checked={!m05} className={!m05 ? 'is-on' : undefined} onClick={() => switchQueue('m08')}>Semantic results<span>{fmt(openCount)}</span></button>
            </div>
            <select className="sm-select" aria-label="Status" value={filter} onChange={event => { setFilter(event.target.value); setPicked(''); }}>
              {(m05 ? PAIR_STATUS : ITEM_STATE).map(value => <option key={value} value={value}>{value ? STATUS_VI[value] ?? value : 'All statuses'}</option>)}
            </select>
            <label className="pr-search"><Icon name="search" size={14} /><input aria-label="Search" placeholder="Search the queue…" value={search} onChange={event => { setSearch(event.target.value); setPicked(''); }} /></label>
            <span className="rv-keys"><span><kbd>J / K</kbd>switch item</span><span><kbd>A</kbd>accept</span><span><kbd>R</kbd>reject</span><span><kbd>E</kbd>evidence</span></span>
          </div>
          {!m05 ? <PublishPanel decided={decidedCount} total={openCount + decidedCount} unpublished={itemsQuery.data?.unpublished} /> : null}
          {staleCode ? <div role="alert" className="pr-note pr-note--warning"><Icon name="alert" size={16} /><span><code>{staleCode}</code> {ERROR_VI[staleCode]}</span><button type="button" className="dp-btn dp-btn--sm pr-push" onClick={reload}>Reload list</button></div> : null}
          {failure ? <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Not authorized to view the queue' : failure.kind === 'error' ? 'Could not load the review queue' : m05 ? 'Entity resolution is not enabled' : 'Quality review is not enabled'} code={failure.code} /><button type="button" className="dp-btn" onClick={() => void activeQuery.refetch()}>Retry</button></section> : null}

          <div className="rv-grid">
            <aside className="en-card rv-list" aria-label="List">
              <div className="rv-list__scroll">
                {m05 ? pairs.map(entry => (
                  <div key={entry.review_requirement_id} role="button" tabIndex={0} aria-pressed={entry.review_requirement_id === curId} className={`rv-li${entry.review_requirement_id === curId ? ' is-on' : ''}`}
                    onClick={() => pick(entry.review_requirement_id)} onKeyDown={event => { if (event.key === 'Enter') pick(entry.review_requirement_id); }}>
                    <span className="rv-li__top"><b title={pairTitle(entry)}>{pairHeading(entry)}</b><StatusChip status={entry.status} /></span>
                    <span className="rv-li__sub">{entry.sides.map(sideTitle).join(' ↔ ')}</span>
                    <span className="rv-li__why">{entry.reason_codes.map(code => <span key={code} title={code}>{reasonText(code)}</span>)}</span>
                  </div>
                )) : items.map(entry => (
                  <div key={entry.requirement_id} role="button" tabIndex={0} aria-pressed={entry.requirement_id === curId} className={`rv-li${entry.requirement_id === curId ? ' is-on' : ''}`}
                    onClick={() => pick(entry.requirement_id)} onKeyDown={event => { if (event.key === 'Enter') pick(entry.requirement_id); }}>
                    <span className="rv-li__top"><b>{itemLabel(entry)}</b><StatusChip status={itemOpen(entry) ? 'OPEN' : (entry.action === 'APPROVE' ? 'APPROVED' : 'REJECTED')} /></span>
                    <span className="rv-li__sub">{entry.display_name ?? entry.asset_id}</span>
                    <span className="rv-chips">{(entry.processors?.length ? entry.processors : ['RULE']).map(code => <span key={code} className={code === 'MODEL' ? 'is-model' : undefined}>{code}</span>)}<span>{itemTitle(entry)}</span></span>
                    <span className="rv-scores"><span>decisions <b>{pctBp(entry.decision_score_bp)}</b></span><span>evidence <b>{pctBp(entry.support_coverage_bp)}</b></span>{entry.action ? <span>{entry.effect_state ?? '—'}</span> : null}</span>
                  </div>
                ))}
                {!activeQuery.isPending && !failure && list.length === 0 ? <div className="rv-empty"><Icon name="check" size={22} /><b>Nothing left to review</b></div> : null}
                {activeQuery.isPending ? <div className="dp-skeleton" style={{height: 160, margin: 12}} /> : null}
              </div>
              <div className="en-foot">Showing {list.length} / {fmt(m05 ? pairsQuery.data?.total : itemsQuery.data?.total)}</div>
            </aside>

            <div className="rv-main">
            <aside className="en-card rv-decide" aria-label="Decision">
              <div className="rv-decide__bar">
                <span className="rv-today">Reviewed today <b>{today}</b> entries <i>(in this browser)</i></span>
                <span style={{flex: 1}} />
                {!curId ? <span className="pr-muted">No item selected.</span> : null}
                {curId && decided ? (
                  <>
                    <StatusChip status={m05 ? (pair?.status ?? 'DECIDED') : (item?.action === 'APPROVE' ? 'APPROVED' : 'REJECTED')} />
                    {!m05 && item?.effect_state === 'FAILED' ? <button type="button" className="dp-btn dp-btn--sm" disabled={reconcile.isPending || !can(COMMAND_ROLES.m08ReviewReconcile)} onClick={() => reconcile.mutate()}><Icon name="refresh" size={13} />Reconcile</button> : null}
                    <button type="button" className="dp-btn dp-btn--sm" aria-expanded={noteOpen} onClick={() => setNoteOpen(!noteOpen)}><Icon name={noteOpen ? 'chevDown' : 'chevRight'} size={12} />Decision details</button>
                  </>
                ) : null}
                {curId && !decided ? (
                  <>
                    <button type="button" className={`dp-btn dp-btn--sm${note.trim() ? ' rv-has-note' : ''}`} aria-expanded={noteOpen} onClick={() => setNoteOpen(!noteOpen)}><Icon name={note.trim() ? 'check' : 'chat'} size={13} />{note.trim() ? `${noteLabel} entered` : `Add ${noteLabel.toLowerCase()}`}</button>
                    <button type="button" className="dp-btn dp-btn--sm dp-btn--primary" aria-disabled={approveOff || !canDecide} disabled={mutation.isPending || approveOff || !canDecide} onClick={() => decide('APPROVE')}><Icon name="check" size={14} />{m05 ? 'APPROVE' : 'Accept this result'}<kbd>A</kbd></button>
                    <button type="button" className="dp-btn dp-btn--sm rv-reject" disabled={mutation.isPending || !canDecide} onClick={() => decide('REJECT')}><Icon name="x" size={14} />{m05 ? 'REJECT' : 'Reject this result'}<kbd>R</kbd></button>
                  </>
                ) : null}
              </div>
              {curId && !decided && (approveOff || !canDecide) ? (
                <div className="rv-decide__notes">
                  {approveOff ? <div role="note" className="pr-note pr-note--running"><Icon name="info" size={14} />Merging two entities is not supported yet — this pair type can only be rejected.</div> : null}
                  {!canDecide ? <div role="note" className="pr-note pr-note--warning"><Icon name="lock" size={14} />The current role cannot decide this queue.</div> : null}
                </div>
              ) : null}
              {curId && !decided && noteOpen ? (
                <div className="rv-form">
                  <label><span>{noteLabel} <b aria-hidden="true">*</b></span>
                    <textarea rows={3} autoFocus aria-label={noteLabel} value={note} placeholder={m05 ? 'Decision note (required)' : 'State why you accept or reject (required)'} onChange={event => { setNote(event.target.value); setErr(''); }} className={err ? 'is-bad' : undefined} /></label>
                  <span className="pr-muted">{m05 ? 'The decision applies to this pair and cannot be changed after submission.' : 'Only affects this result, not other files or results.'}</span>
                </div>
              ) : null}
              {err ? <span className="rv-err rv-decide__err" role="alert">{err}</span> : null}
              {curId && decided && noteOpen ? (
                <div className="rv-done">
                  <div className="rv-facts">{(m05
                    ? [['Action', pair?.decision?.action ?? '—'], ['Request number', String(pair?.requirement_count ?? 1)]]
                    : [['Applied to semantic enrichment', item?.effect_state ?? '—'], ['Receipt', item?.receipt_state ?? '—'], ['New result', item?.result_artifact_id ?? '—']]).map(([key, value]) => <div key={key}><span>{key}</span><span>{value}</span></div>)}</div>
                  <div className="rv-note"><span>{noteLabel.toLowerCase()} · {(m05 ? pair?.decision?.actor_id : item?.actor_id) ?? '—'} · {timeText(m05 ? pair?.decision?.decided_at : item?.decided_at)}</span>{(m05 ? pair?.decision?.note : item?.reason) || '—'}</div>
                  <span className="rv-lock"><Icon name="lock" size={12} />Decisions are immutable — they cannot be edited.</span>
                  {m05 && pair?.decision?.relation_id ? <span className="rv-mono">relation_id <IdChip value={pair.decision.relation_id} /></span> : null}
                </div>
              ) : null}
            </aside>

            <section className="en-card rv-evidence" aria-label="Evidence">
              {!curId ? <div className="rv-empty">Select an item to view its evidence</div> : null}
              {pair ? (
                <div className="rv-pad">
                  <div className="rv-title"><b title={pairTitle(pair)}>{pairHeading(pair)}</b><span style={{flex: 1}} />{pair.reason_codes.map(code => <span key={code} className="rv-why" title={code}><Icon name="info" size={12} />{reasonText(code)}</span>)}</div>
                  <div className="rv-matched"><span className="qd-lbl">Deterministic matching values</span>
                    {pair.matched.map((match, index) => <span key={index} className="rv-match"><b>{matchedLabel(match.left_role, match.right_role)}</b><i>= {match.value}</i></span>)}
                    {pair.matched.length === 0 ? <span className="pr-muted">No deterministic matching values</span> : null}</div>
                  <div className="rv-pair">
                    {pair.sides[0] ? <Side side={pair.sides[0]} label="SIDE A" /> : null}
                    {pair.sides[1] ? <Side side={pair.sides[1]} label="SIDE B" /> : null}
                  </div>
                  {evOpen ? <div className="rv-facts"><div className="qd-lbl">Link details</div>{[['Status', STATUS_VI[pair.status] ?? pair.status], ['Candidate type', pair.candidate_kind ?? '—'], ['Reason code', pair.reason_codes.join(', ') || '—'], ['Review request number', String(pair.requirement_count ?? 1)]].map(([key, value]) => <div key={key}><span>{key}</span><span>{value}</span></div>)}</div> : null}
                </div>
              ) : null}
              {item ? (
                <div className="rv-pad">
                  <div className="rv-title"><b>{itemLabel(item)}</b><span className="pr-muted">Derived from: {item.display_name ?? item.asset_id}</span><span style={{flex: 1}} />
                    {(item.processors?.length ? item.processors : ['RULE']).map(code => <span key={code} className="rv-chip">{code}</span>)}<span className="rv-chip">{itemTitle(item)}</span></div>
                  <div><div className="qd-lbl">Value</div><div className="rv-value"><div>{valueShort(item.value)}</div>{valueJson(item.value) ? <pre>{valueJson(item.value)}</pre> : null}</div></div>
                  {quoteOf(item) ? <div><div className="qd-lbl">Model citation</div><blockquote className="rv-quote">“{quoteOf(item)}”</blockquote></div> : null}
                  <div className="rv-stats"><div title="decision_score_bp"><b>{pctBp(item.decision_score_bp)}</b><span>Decision score</span></div><div title="support_coverage_bp"><b>{pctBp(item.support_coverage_bp)}</b><span>Evidence coverage</span></div><div title="reason_codes"><b>{fmt(item.reason_codes.length)}</b><span>Review reason</span></div></div>
                  <div><div className="qd-lbl">Why review is needed</div>{item.reason_codes.map(code => <div key={code} className="rv-reason"><Icon name="info" size={14} /><span><code>{code}</code><span>{REASON_VI[code] ?? 'No description for this code.'}</span></span></div>)}</div>
                  {evOpen ? (
                    <div className="rv-facts"><div className="qd-lbl">Evidence lines from normalization</div>
                      {detailQuery.isPending ? <div className="dp-skeleton" style={{height: 60}} /> : null}
                      {(detailQuery.data?.evidence ?? []).map((line, index) => (
                        <div key={`${line.object_id}-${index}`} className="rv-line"><span>#{line.reading_order ?? '—'}</span>
                          <span>{line.text ? highlightQuote(line.text, quoteOf(item)).map((part, at) => part.hit ? <mark key={at}>{part.t}</mark> : <span key={at}>{part.t}</span>) : <i className="pr-muted">{line.kind ?? 'evidence'} · no text</i>}</span>
                          <span>{line.support_role ?? '—'}</span></div>
                      ))}
                      {detailQuery.isSuccess && detailQuery.data.evidence.length === 0 ? <span className="pr-muted">No evidence lines.</span> : null}
                    </div>
                  ) : null}
                </div>
              ) : null}
            </section>

            </div>
          </div>
        </>
      )}
      {toast ? <div role="status" className="pr-toast"><Icon name="check" size={14} />{toast}<button type="button" className="dp-btn dp-btn--sm" onClick={() => setToast('')}>Close</button></div> : null}
    </div>
  );
}

export type {ReviewItem};
