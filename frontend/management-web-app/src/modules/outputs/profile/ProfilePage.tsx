import {useQuery} from '@tanstack/react-query';
import {useState, type ReactNode} from 'react';
import {Link, useNavigate, useParams} from 'react-router-dom';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {failureOf, type CardFailure} from '../../../shared/api/failure';
import {TYPE_META} from '../entities/entitiesModel';
import {
  artifactText, conflictLabel, DISPOSITION_LABEL, EGO, egoNodes, entityTypeLabel, formatValue, groupHits, hitPath, profileQueries, provenanceOf, reasonLabel, relationLabel, roleLabel, zoneMeta,
  blockLabel, type Artifact, type EntityDetail, type Member,
} from './profileModel';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import './profile.css';

type TabKey = 'rel' | 'mem' | 'why' | 'rev';
const iconOf = (type: string) => (TYPE_META[type]?.icon ?? 'pkg') as IconName;

function Off({failure, title}: {failure: NonNullable<CardFailure>; title: string}) {
  return <div className="pf-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Không có quyền xem' : failure.kind === 'error' ? 'Không tải được dữ liệu' : title} code={failure.code} /></div>;
}

function SearchBox() {
  const {session} = useSession();
  const navigate = useNavigate();
  const [typed, setTyped] = useState('');
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const search = useQuery(profileQueries.search(session, q));
  const groups = groupHits(search.data?.items ?? []);
  const change = (value: string) => {
    setTyped(value);
    setOpen(true);
    setTimeout(() => setQ(value.trim()), 250);
  };
  return (
    <div className="pf-search">
      <label><Icon name="search" size={15} /><input role="combobox" aria-expanded={open && q !== ''} aria-label="Tìm hồ sơ" value={typed} onChange={event => change(event.target.value)} onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 120)} placeholder="Tìm hồ sơ theo mã hoặc tên (KH-004812, CS-0412…)" /></label>
      {open && q !== '' ? (
        <div role="listbox" className="pf-list">
          {groups.map(group => (
            <div key={group.label}><div className="pf-list__group">{group.label}</div>
              {group.items.map(hit => <div key={`${hit.kind}-${hit.id}`} role="option" aria-selected={false} className="pf-opt" onMouseDown={() => { setOpen(false); setTyped(''); setQ(''); navigate(hitPath(hit)); }}><Icon name={(hit.kind === 'DOCUMENT' ? 'file' : iconOf(hit.entity_type ?? '')) as IconName} size={14} /><span><b>{hit.title}</b><i>{hit.subtitle ?? ''}</i></span></div>)}
            </div>
          ))}
          {search.isPending ? <div className="pf-opt pf-muted">Đang tìm…</div> : null}
          {!search.isPending && groups.length === 0 ? <div className="pf-opt pf-muted">Không tìm thấy hồ sơ</div> : null}
          {search.data && !search.data.explorer_ready ? <div className="pf-opt pf-muted">Chỉ mục explorer chưa sẵn sàng — chỉ tìm được tài liệu.</div> : null}
        </div>
      ) : null}
    </div>
  );
}

function Ego({entity}: {entity: EntityDetail}) {
  const navigate = useNavigate();
  const nodes = egoNodes(entity);
  return (
    <div className="pf-ego"><div className="pf-ego__canvas" style={{width: EGO.width, height: EGO.height}}>
      <svg width={EGO.width} height={EGO.height} aria-hidden="true">{nodes.map(node => {
        const x1 = node.direction === 'IN' ? node.x + 76 : EGO.cx + 70;
        const x2 = node.direction === 'IN' ? EGO.cx - 70 : node.x - 76;
        return <g key={`${node.direction}-${node.id}`} style={{color: 'var(--color-text-tertiary)'}}><line x1={x1} y1={node.direction === 'IN' ? node.y : EGO.cy} x2={x2} y2={node.direction === 'IN' ? EGO.cy : node.y} stroke="currentColor" strokeWidth="1.6" />
          <polygon points={node.direction === 'IN' ? `${x2 - 8},${EGO.cy - 5} ${x2},${EGO.cy} ${x2 - 8},${EGO.cy + 5}` : `${x2 - 8},${node.y - 5} ${x2},${node.y} ${x2 - 8},${node.y + 5}`} fill="currentColor" /></g>;
      })}</svg>
      <div className="pf-ego__center"><b>{entity.title}</b><i>{entityTypeLabel(entity.entity_type)}</i></div>
      {nodes.map(node => (
        <button key={`${node.direction}-${node.id}`} type="button" className="pf-ego__node" style={{left: node.x - 76, top: node.y - 22}} onClick={() => navigate(`/outputs/entities/${encodeURIComponent(node.id)}`)} title={node.label}>
          <Icon name={iconOf(node.type)} size={11} /><span><b>{node.title}</b><i>{node.label}</i></span>
        </button>
      ))}
      <span className="pf-ego__lbl" style={{left: 8}}>Vào</span><span className="pf-ego__lbl" style={{right: 8}}>Ra</span>
    </div>{nodes.length === 0 ? <p className="pf-muted pf-pad">Chưa có quan hệ với thực thể khác.</p> : null}</div>
  );
}

function MemberCard({member, index}: {member: Member; index: number}) {
  const entries = Object.entries(member.values);
  return (
    <div className="pf-member">
      <div className="pf-member__head"><span aria-hidden="true" className="pr-mono-tile">{(member.source_display_name ?? '?').slice(0, 2).toUpperCase()}</span><b>{member.asset_display_name ?? member.source_display_name ?? `Hồ sơ #${index + 1}`}</b>{member.mention?.reading_order ? <span className="pr-muted">reading_order {member.mention.reading_order}</span> : null}</div>
      {member.mention?.text ? <div className="pf-quote"><span className="pr-muted">document_name · <code>{member.mention.document_name}</code> · dòng bằng chứng đã chuẩn hóa</span><span>“{member.mention.text}”</span></div> : null}
      {entries.map(([role, value]) => <div key={role} className="pf-kvrow"><span>{roleLabel(role, member.entity_type)}</span><span>{formatValue(value)}</span><span className="pr-muted">{member.states[role] ?? ''}</span></div>)}
      {Object.keys(member.references).length ? <div className="pf-kvrow"><span>references</span><span className="pf-refs">{Object.values(member.references).flat().slice(0, 4).map(ref => <IdChip key={ref} value={ref} />)}</span><span /></div> : null}
    </div>
  );
}

function EntityView({id}: {id: string}) {
  const {session} = useSession();
  const detail = useQuery(profileQueries.entity(session, id));
  const profile = useQuery(profileQueries.entityProfile(session, id));
  const [tab, setTab] = useState<TabKey>('rel');
  const entity = detail.data;
  const failure = failureOf(detail.error);
  if (failure) return <section className="pf-card"><h1 className="dp-sr-only">Hồ sơ 360</h1><Off failure={failure} title="Explorer chưa sẵn sàng" /></section>;
  if (!entity) return <div className="pf-skel"><div className="dp-skeleton" style={{height: 90}} /><div className="dp-skeleton" style={{height: 260}} /></div>;
  const golden = entity.golden.filter(item => item.role !== 'MENTION_KEY' && item.value);
  const total = entity.relations.reduce((t, group) => t + group.total, 0);
  const tabs: [TabKey, string, number][] = [['rel', 'Quan hệ', total], ['mem', 'Thành viên', entity.members.length], ['why', 'Vì sao liên kết', entity.linking.length], ['rev', 'Review', entity.reviews.length]];
  const facts = profile.data?.facts ?? [];
  const docs = profile.data?.documents ?? [];
  const pf = failureOf(profile.error);
  const memberLabel = new Map(entity.members.map((member, index) => [member.member_id, index + 1]));
  return (
    <>
      <header className="pf-head">
        <span className="pf-head__icon" style={{color: TYPE_META[entity.entity_type]?.color}}><Icon name={iconOf(entity.entity_type)} size={26} /></span>
        <div className="pf-head__text"><span className="pf-kind">{entityTypeLabel(entity.entity_type)}</span><h1>{entity.title}</h1>{entity.subtitle ? <span className="pf-muted">{entity.subtitle}</span> : null}</div>
        <div className="pf-head__meta">{entity.sources.map(name => <span key={name} className="pf-src"><span aria-hidden="true">{name.slice(0, 2).toUpperCase()}</span>{name}</span>)}<span className="pf-muted">entity_id</span><IdChip value={entity.entity_id} /><span className="pr-mono-md">v{entity.version}</span>
          {entity.in_review ? <span className="en-review"><Icon name="scan" size={11} />Có cặp chờ duyệt</span> : null}</div>
      </header>

      <div className="pf-grid">
        <div className="pf-main">
          <section className="pf-card" aria-label="Golden record"><div className="pf-card__head"><h2>Golden record</h2><span>role → giá trị · M05</span></div>
            {golden.map(item => (
              <div key={item.role} className="pf-golden"><span>{roleLabel(item.role, entity.entity_type)}</span>
                <span className="pf-golden__v">{item.value}{item.distinct_values > 1 ? <span title={`Có ${item.distinct_values} giá trị khác nhau giữa các nguồn`} aria-label="Có giá trị khác nhau giữa nguồn" className="pf-warn"><Icon name="tri" size={15} /></span> : null}</span>
                <code>{item.canonical_path ?? '—'}</code><span className="pf-muted">{item.contributors} contributor · {item.distinct_values} giá trị khác nhau</span><span className="pf-muted">rule: {item.rule ?? '—'}</span></div>
            ))}{golden.length === 0 ? <p className="pf-muted pf-pad">Chưa có thuộc tính hợp nhất.</p> : null}</section>

          <section className="pf-card"><div role="tablist" className="pf-tabs">{tabs.map(([key, label, n]) => <button key={key} type="button" role="tab" aria-selected={tab === key} className={tab === key ? 'is-on' : ''} onClick={() => setTab(key)}>{label}<span>{n}</span></button>)}</div>
            {tab === 'rel' ? (
              <div className="pf-tabbody"><Ego entity={entity} />
                <div className="pf-rels">{entity.relations.map(group => <div key={`${group.type}-${group.direction}`}><b>{relationLabel(group.type, group.direction as 'IN' | 'OUT')}</b><span className="pf-muted">{group.direction}</span>
                  <span>{group.items.map(item => <Link key={item.entity_id} to={`/outputs/entities/${encodeURIComponent(item.entity_id)}`}>{item.title}</Link>)}</span><span className="pf-muted">total {group.total}</span></div>)}
                  {entity.relations.length === 0 ? <div className="pf-muted">Chưa có quan hệ</div> : null}</div></div>
            ) : null}
            {tab === 'mem' ? <div className="pf-tabbody">{entity.members.map((member, index) => <MemberCard key={member.member_id} member={member} index={index} />)}</div> : null}
            {tab === 'why' ? (
              <div className="pf-tabbody">
                {entity.linking.map((link, index) => (
                  <div key={index} className="pf-link">
                    <div className="pf-link__top"><span className="pf-zone" style={{color: zoneMeta[link.zone]?.color}} title="zone">{zoneMeta[link.zone]?.label ?? link.zone}</span>
                      {link.reason_codes.map(code => <span key={code} className="pr-chip">{reasonLabel(code)}</span>)}<span style={{flex: 1}} />{link.score_bp != null ? <span className="pr-muted">score_bp <b className="pr-mono-md">{link.score_bp}</b></span> : null}</div>
                    {(link.members ?? []).length ? <div className="pf-muted">Hồ sơ #{memberLabel.get(link.members![0]!)} ↔ Hồ sơ #{memberLabel.get(link.members![1] ?? '')} · tìm thấy nhau nhờ {link.blocks.map(code => blockLabel[code] ?? code).join(', ') || '—'}</div> : null}
                    {link.matched.map((m, i) => <div key={i} className="pf-match"><div><span>left_role · {m.left_role}</span><b>{m.value}</b></div><span>=</span><div><span>right_role · {m.right_role}</span><b>{m.value}</b></div></div>)}
                    {link.conflicts.map(conflict => <div key={conflict.code} className="pf-conflict"><Icon name="alert" size={14} /><span><b>Xung đột:</b> {conflictLabel(conflict.code)}</span></div>)}
                  </div>
                ))}
                {entity.linking.length === 0 ? <p className="pf-muted">Thực thể này chỉ có một hồ sơ nguồn nên chưa có quyết định liên kết nào.</p> : null}
                <div className="pf-near"><span className="pf-lbl">near_misses · hiển thị {entity.near_misses.length} / near_miss_total {entity.near_miss_total}</span>
                  {entity.near_misses.map((near, index) => <div key={index}><span>{near.other_card ? <Link to={`/outputs/entities/${encodeURIComponent(near.other_card.entity_id)}`}>{near.other_card.title}</Link> : '—'}</span><span className="pf-muted">{near.reason_codes.map(reasonLabel).join(' · ') || near.zone}</span><span className="pr-mono-md">{near.score_bp ?? '—'} bp</span></div>)}</div>
              </div>
            ) : null}
            {tab === 'rev' ? (
              <div className="pf-tabbody">{entity.reviews.map(review => (
                <div key={review.review_requirement_id} className="pf-review"><Icon name="scan" size={18} /><div><b>{review.sides.map(side => side.entity?.title ?? '—').join(' ↔ ')}</b><span className="pf-muted">{review.status ?? 'PENDING'} · {review.reason_codes.map(reasonLabel).join(' · ')}</span></div><Link className="dp-btn dp-btn--sm" to="/quality/review">Mở trong Review Workspace<Icon name="arrow" size={13} /></Link></div>
              ))}{entity.reviews.length === 0 ? <div className="pf-empty"><b>Không có cặp nào chờ duyệt</b><span>Mọi liên kết của thực thể này đã được quyết định.</span></div> : null}</div>
            ) : null}
          </section>
        </div>

        <aside className="pf-side">
          <section className="pf-card" aria-label="Làm giàu ngữ nghĩa"><div className="pf-card__head"><h2>Làm giàu ngữ nghĩa</h2><span>M06</span></div>
            {pf ? <Off failure={pf} title="M06 chưa được bật" /> : profile.isPending ? <div className="pf-pad"><div className="dp-skeleton" style={{height: 40}} /></div> : (
              <>{facts.map(fact => <FactRow key={fact.artifact_id} fact={fact} />)}{facts.length === 0 ? <p className="pf-muted pf-pad">Chưa có kết quả làm giàu cho thực thể này.</p> : null}</>
            )}</section>
          <section className="pf-card" aria-label="Mentions trong tài liệu"><div className="pf-card__head"><h2>Mentions trong tài liệu</h2></div>
            {docs.map(doc => <Link key={doc.asset_id} className="pf-doclink" to={`/outputs/documents/${encodeURIComponent(doc.asset_id)}`}><Icon name="file" size={14} /><span>{doc.document_name}</span><Icon name="arrow" size={12} /></Link>)}
            {docs.length === 0 ? <p className="pf-muted pf-pad">Chưa có tài liệu nhắc tới thực thể này.</p> : null}</section>
        </aside>
      </div>
    </>
  );
}

function FactRow({fact}: {fact: Artifact}) {
  return (
    <div className="pf-fact"><span className="pf-muted">{fact.semantic_key}</span>
      <span className="pf-fact__v">{artifactText(fact) || '—'}</span>
      <span className="pf-fact__meta"><span title="disposition" className={`pf-disp pf-disp--${fact.disposition}`}>{DISPOSITION_LABEL[fact.disposition] ?? fact.disposition}</span><span title="provenance" className="pr-mono-md">{provenanceOf(fact)}</span><span className="pf-muted">{fact.evidence_count} evidence</span></span></div>
  );
}

function DocumentView({id}: {id: string}) {
  const {session} = useSession();
  const query = useQuery(profileQueries.document(session, id));
  const failure = failureOf(query.error);
  if (failure) return <section className="pf-card"><h1 className="dp-sr-only">Hồ sơ tài liệu</h1><Off failure={failure} title="M06 chưa được bật" /></section>;
  const data = query.data;
  if (!data) return <div className="pf-skel"><div className="dp-skeleton" style={{height: 90}} /><div className="dp-skeleton" style={{height: 260}} /></div>;
  const doc = data.document;
  const review = (item: Artifact | null | undefined) => item?.disposition === 'REVIEW_REQUIRED';
  const mentions = data.mentions;
  const section = (title: string, sub: string | null, body: ReactNode) => <section className="pf-card"><div className="pf-card__head"><h2>{title}</h2>{sub ? <span>{sub}</span> : null}</div>{body}</section>;
  return (
    <>
      <header className="pf-head">
        <span className="pf-head__icon" style={{color: 'var(--color-review-fg)'}}><Icon name="file" size={26} /></span>
        <div className="pf-head__text"><span className="pf-kind">Tài liệu</span><h1>{doc.document_name}</h1><span className="pf-muted">{doc.artifacts} artifact · {doc.accepted} đã chấp nhận · {doc.review_required} cần duyệt</span></div>
        <div className="pf-head__meta"><span className="pf-muted">asset_id</span><IdChip value={doc.asset_id} /></div>
      </header>
      <div className="pf-grid pf-grid--doc">
        <div className="pf-main">
          {section('Tóm tắt tài liệu', 'document.type · document.summary · M06', (
            <div className="pf-body"><span className="pf-fact__meta"><span className="pf-muted">document.type</span><b>{artifactText(doc.document_type) || '—'}</b>{doc.document_type ? <span className={`pf-disp pf-disp--${doc.document_type.disposition}`} title="disposition">{DISPOSITION_LABEL[doc.document_type.disposition] ?? doc.document_type.disposition}</span> : null}</span>
              <p>{artifactText(doc.summary) || 'Chưa có tóm tắt.'}</p>
              {review(doc.summary) ? <span className="pf-muted">Tóm tắt do mô hình tạo, chưa được người duyệt — chỉ là dòng bằng chứng ngắn, không phải toàn văn.</span> : null}</div>
          ))}
          {section('Chủ đề', null, <div className="pf-chips">{doc.topics.map(topic => <span key={topic.artifact_id} className="pr-chip" title={DISPOSITION_LABEL[topic.disposition]}>{artifactText(topic)}</span>)}{doc.topics.length === 0 ? <span className="pf-muted">Chưa có chủ đề.</span> : null}</div>)}
          {section('Claims', null, <>{doc.claims.map((claim, index) => <div key={claim.artifact_id} className="pf-claim"><span className="pr-mono-md">{index + 1}</span><span>{claim.details.predicate ?? claim.semantic_key}{claim.details.polarity ? ` · ${claim.details.polarity}` : ''}</span><span title="provenance" className="pf-muted">{provenanceOf(claim)} · {DISPOSITION_LABEL[claim.disposition] ?? claim.disposition}</span></div>)}{doc.claims.length === 0 ? <p className="pf-muted pf-pad">Chưa có claim.</p> : null}</>)}
        </div>
        <section className="pf-card" aria-label="Mentions trong tài liệu"><div className="pf-card__head"><h2>Mentions trong tài liệu</h2><span>giá trị · thực thể được liên kết</span></div>
          <div className="pf-mentions"><div className="pf-mrow pf-mrow--head"><span>Dòng</span><span>Giá trị</span><span>Thực thể liên kết</span></div>
            {mentions.map((mention, index) => {
              const linked = mention.linked?.length ? mention.linked : mention.via_entity ? [mention.via_entity] : [];
              return <div key={index} className="pf-mrow"><span className="pr-mono-md">{mention.line ?? '—'}</span><span title={mention.text ?? undefined}>{mention.identifier ?? mention.text ?? '—'}</span>
                <span>{linked.length ? linked.map(entity => <Link key={entity.entity_id} className="pf-ent" to={`/outputs/entities/${encodeURIComponent(entity.entity_id)}`}>{entity.title}<Icon name="arrow" size={11} /></Link>) : <span className="pf-muted">chưa liên kết</span>}</span></div>;
            })}
            {mentions.length === 0 ? <p className="pf-muted pf-pad">Tài liệu chưa có mention nào.</p> : null}</div>
          <div className="pf-foot"><Link to="/outputs/chunks">Mở kết quả chunk (M07)<Icon name="arrow" size={13} /></Link></div></section>
      </div>
    </>
  );
}

export function ProfilePage() {
  const {entityId, assetId} = useParams();
  return (
    <div className="pf">
      <div className="pf-top"><span className="dp-overline">Kết quả xử lý · {assetId ? 'Hồ sơ tài liệu' : 'Hồ sơ 360'}</span><SearchBox /></div>
      {assetId ? <DocumentView key={assetId} id={assetId} /> : entityId ? <EntityView key={entityId} id={entityId} /> : null}
    </div>
  );
}
