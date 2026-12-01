import {useQuery} from '@tanstack/react-query';
import {useState, type ReactNode} from 'react';
import {Link, useNavigate, useParams} from 'react-router-dom';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {failureOf, type CardFailure} from '../../../shared/api/failure';
import {TYPE_META} from '../entities/entities.model';
import {
  artifactText, conflictLabel, decidedByPerson, EGO, egoNodes, entityTypeLabel, formatValue, groupHits, hitPath, profileQueries, provenanceOf, reasonLabel, relationLabel, roleLabel, statusOf, zoneMeta,
  blockLabel, type Artifact, type EntityDetail, type Member,
} from './profile.model';
import '../../../shared/styles/processing-runs.css';
import '../../../shared/styles/entities.css';
import './profile.css';

type TabKey = 'rel' | 'mem' | 'why' | 'rev';
const iconOf = (type: string) => (TYPE_META[type]?.icon ?? 'pkg') as IconName;

function Off({failure, title}: {failure: NonNullable<CardFailure>; title: string}) {
  return <div className="pf-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Not authorized' : failure.kind === 'error' ? 'Could not load data' : title} code={failure.code} /></div>;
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
      <label><Icon name="search" size={15} /><input role="combobox" aria-expanded={open && q !== ''} aria-label="Search profiles" value={typed} onChange={event => change(event.target.value)} onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 120)} placeholder="Search profiles by key or name (KH-004812, CS-0412…)" /></label>
      {open && q !== '' ? (
        <div role="listbox" className="pf-list">
          {groups.map(group => (
            <div key={group.label}><div className="pf-list__group">{group.label}</div>
              {group.items.map(hit => <div key={`${hit.kind}-${hit.id}`} role="option" aria-selected={false} className="pf-opt" onMouseDown={() => { setOpen(false); setTyped(''); setQ(''); navigate(hitPath(hit)); }}><Icon name={(hit.kind === 'DOCUMENT' ? 'file' : iconOf(hit.entity_type ?? '')) as IconName} size={14} /><span><b>{hit.title}</b><i>{hit.subtitle ?? ''}</i></span></div>)}
            </div>
          ))}
          {search.isPending ? <div className="pf-opt pf-muted">Searching…</div> : null}
          {!search.isPending && groups.length === 0 ? <div className="pf-opt pf-muted">No profile found</div> : null}
          {search.data && !search.data.explorer_ready ? <div className="pf-opt pf-muted">Explorer index not ready — documents only.</div> : null}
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
      <span className="pf-ego__lbl" style={{left: 8}}>Go</span><span className="pf-ego__lbl" style={{right: 8}}>Ra</span>
    </div>{nodes.length === 0 ? <p className="pf-muted pf-pad">No relations to other entities.</p> : null}</div>
  );
}

function MemberCard({member, index}: {member: Member; index: number}) {
  const entries = Object.entries(member.values);
  return (
    <div className="pf-member">
      <div className="pf-member__head"><span aria-hidden="true" className="pr-mono-tile">{(member.source_display_name ?? '?').slice(0, 2).toUpperCase()}</span><b>{member.asset_display_name ?? member.source_display_name ?? `Record #${index + 1}`}</b>{member.mention?.reading_order ? <span className="pr-muted">reading_order {member.mention.reading_order}</span> : null}</div>
      {member.mention?.text ? <div className="pf-quote"><span className="pr-muted">document_name · <code>{member.mention.document_name}</code> · normalized evidence line</span><span>“{member.mention.text}”</span></div> : null}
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
  if (failure) return <section className="pf-card"><h1 className="dp-sr-only">360° Profile</h1><Off failure={failure} title="Explorer not ready" /></section>;
  if (!entity) return <div className="pf-skel"><div className="dp-skeleton" style={{height: 90}} /><div className="dp-skeleton" style={{height: 260}} /></div>;
  const golden = entity.golden.filter(item => item.role !== 'MENTION_KEY' && item.value);
  const total = entity.relations.reduce((t, group) => t + group.total, 0);
  const tabs: [TabKey, string, number][] = [['rel', 'Relations', total], ['mem', 'Members', entity.members.length], ['why', 'Why linked', entity.linking.length], ['rev', 'Review', entity.reviews.length]];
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
          {entity.in_review ? <span className="en-review"><Icon name="scan" size={11} />Has pairs pending review</span> : null}</div>
      </header>

      <div className="pf-grid">
        <div className="pf-main">
          <section className="pf-card" aria-label="Golden record"><div className="pf-card__head"><h2>Golden record</h2><span>attribute → value · entity resolution</span></div>
            {golden.map(item => (
              <div key={item.role} className="pf-golden"><span>{roleLabel(item.role, entity.entity_type)}</span>
                <span className="pf-golden__v">{item.value}{item.distinct_values > 1 ? <span title={`${item.distinct_values} values differ across sources`} aria-label="Values differ across sources" className="pf-warn"><Icon name="tri" size={15} /></span> : null}</span>
                <code>{item.canonical_path ?? '—'}</code><span className="pf-muted">{item.contributors} contributor · {item.distinct_values} differing values</span><span className="pf-muted">rule: {item.rule ?? '—'}</span></div>
            ))}{golden.length === 0 ? <p className="pf-muted pf-pad">No merged attributes yet.</p> : null}</section>

          <section className="pf-card"><div role="tablist" className="pf-tabs">{tabs.map(([key, label, n]) => <button key={key} type="button" role="tab" aria-selected={tab === key} className={tab === key ? 'is-on' : ''} onClick={() => setTab(key)}>{label}<span>{n}</span></button>)}</div>
            {tab === 'rel' ? (
              <div className="pf-tabbody"><Ego entity={entity} />
                <div className="pf-rels">{entity.relations.map(group => <div key={`${group.type}-${group.direction}`}><b>{relationLabel(group.type, group.direction as 'IN' | 'OUT')}</b><span className="pf-muted">{group.direction}</span>
                  <span>{group.items.map(item => <Link key={item.entity_id} to={`/outputs/entities/${encodeURIComponent(item.entity_id)}`}>{item.title}</Link>)}</span><span className="pf-muted">total {group.total}</span></div>)}
                  {entity.relations.length === 0 ? <div className="pf-muted">No relations yet</div> : null}</div></div>
            ) : null}
            {tab === 'mem' ? <div className="pf-tabbody">{entity.members.map((member, index) => <MemberCard key={member.member_id} member={member} index={index} />)}</div> : null}
            {tab === 'why' ? (
              <div className="pf-tabbody">
                {entity.linking.map((link, index) => (
                  <div key={index} className="pf-link">
                    <div className="pf-link__top"><span className="pf-zone" style={{color: zoneMeta[link.zone]?.color}} title="zone">{zoneMeta[link.zone]?.label ?? link.zone}</span>
                      {link.reason_codes.map(code => <span key={code} className="pr-chip">{reasonLabel(code)}</span>)}<span style={{flex: 1}} />{link.score_bp != null ? <span className="pr-muted">score_bp <b className="pr-mono-md">{link.score_bp}</b></span> : null}</div>
                    {(link.members ?? []).length ? <div className="pf-muted">Record #{memberLabel.get(link.members![0]!)} ↔ Record #{memberLabel.get(link.members![1] ?? '')} · matched on {link.blocks.map(code => blockLabel[code] ?? code).join(', ') || '—'}</div> : null}
                    {link.matched.map((m, i) => <div key={i} className="pf-match"><div><span>left_role · {m.left_role}</span><b>{m.value}</b></div><span>=</span><div><span>right_role · {m.right_role}</span><b>{m.value}</b></div></div>)}
                    {link.conflicts.map(conflict => <div key={conflict.code} className="pf-conflict"><Icon name="alert" size={14} /><span><b>Conflicts:</b> {conflictLabel(conflict.code)}</span></div>)}
                  </div>
                ))}
                {entity.linking.length === 0 ? <p className="pf-muted">This entity has only one source record, so there are no linking decisions.</p> : null}
                <div className="pf-near"><span className="pf-lbl">near_misses · showing {entity.near_misses.length} / near_miss_total {entity.near_miss_total}</span>
                  {entity.near_misses.map((near, index) => <div key={index}><span>{near.other_card ? <Link to={`/outputs/entities/${encodeURIComponent(near.other_card.entity_id)}`}>{near.other_card.title}</Link> : '—'}</span><span className="pf-muted">{near.reason_codes.map(reasonLabel).join(' · ') || near.zone}</span><span className="pr-mono-md">{near.score_bp ?? '—'} bp</span></div>)}</div>
              </div>
            ) : null}
            {tab === 'rev' ? (
              <div className="pf-tabbody">{entity.reviews.map(review => (
                <div key={review.review_requirement_id} className="pf-review"><Icon name="scan" size={18} /><div><b>{review.sides.map(side => side.entity?.title ?? '—').join(' ↔ ')}</b><span className="pf-muted">{review.status ?? 'PENDING'} · {review.reason_codes.map(reasonLabel).join(' · ')}</span></div><Link className="dp-btn dp-btn--sm" to="/quality/review">Open in Review<Icon name="arrow" size={13} /></Link></div>
              ))}{entity.reviews.length === 0 ? <div className="pf-empty"><b>No pairs pending review</b><span>Every link for this entity has been decided.</span></div> : null}</div>
            ) : null}
          </section>
        </div>

        <aside className="pf-side">
          <section className="pf-card" aria-label="Semantic enrichment"><div className="pf-card__head"><h2>Semantic enrichment</h2><span>Semantic enrichment</span></div>
            {pf ? <Off failure={pf} title="Semantic enrichment is not enabled" /> : profile.isPending ? <div className="pf-pad"><div className="dp-skeleton" style={{height: 40}} /></div> : (
              <>{facts.map(fact => <FactRow key={fact.artifact_id} fact={fact} />)}{facts.length === 0 ? <p className="pf-muted pf-pad">No enrichment results for this entity yet.</p> : null}</>
            )}</section>
          <section className="pf-card" aria-label="Document mentions"><div className="pf-card__head"><h2>Document mentions</h2></div>
            {docs.map(doc => <Link key={doc.asset_id} className="pf-doclink" to={`/outputs/documents/${encodeURIComponent(doc.asset_id)}`}><Icon name="file" size={14} /><span>{doc.document_name}</span><Icon name="arrow" size={12} /></Link>)}
            {docs.length === 0 ? <p className="pf-muted pf-pad">No documents mention this entity yet.</p> : null}</section>
        </aside>
      </div>
    </>
  );
}

function StatusTag({item}: {item: Artifact}) {
  const status = statusOf(item);
  const icon: IconName = status.tone === 'REVIEW_REQUIRED' ? 'tri' : status.tone === 'REJECTED' ? 'x' : 'check';
  return <span className={`pf-disp pf-disp--${status.tone}`} title={item.disposition}><Icon name={icon} size={11} />{status.label}</span>;
}

function FactRow({fact}: {fact: Artifact}) {
  return (
    <div className="pf-fact"><span className="pf-muted">{fact.semantic_key}</span>
      <span className="pf-fact__v">{artifactText(fact) || '—'}</span>
      <span className="pf-fact__meta"><StatusTag item={fact} /><span title="provenance" className="pr-mono-md">{provenanceOf(fact)}</span><span className="pf-muted">{fact.evidence_count} evidence</span></span></div>
  );
}

function DocumentView({id}: {id: string}) {
  const {session} = useSession();
  const query = useQuery(profileQueries.document(session, id));
  const failure = failureOf(query.error);
  if (failure) return <section className="pf-card"><h1 className="dp-sr-only">Document profile</h1><Off failure={failure} title="Semantic enrichment is not enabled" /></section>;
  const data = query.data;
  if (!data) return <div className="pf-skel"><div className="dp-skeleton" style={{height: 90}} /><div className="dp-skeleton" style={{height: 260}} /></div>;
  const doc = data.document;
  const shown = [doc.document_type, doc.summary, ...doc.topics, ...doc.claims].filter((item): item is Artifact => Boolean(item));
  const byPerson = shown.filter(item => item.disposition === 'ACCEPTED' && decidedByPerson(item)).length;
  const rejected = Math.max(0, doc.artifacts - doc.accepted - doc.review_required);
  const mentions = data.mentions;
  const section = (title: string, sub: string | null, body: ReactNode) => <section className="pf-card"><div className="pf-card__head"><h2>{title}</h2>{sub ? <span>{sub}</span> : null}</div>{body}</section>;
  return (
    <>
      <header className="pf-head">
        <span className="pf-head__icon" style={{color: 'var(--color-review-fg)'}}><Icon name="file" size={26} /></span>
        <div className="pf-head__text"><span className="pf-kind">Document</span><h1>{doc.document_name}</h1><span className="pf-muted">{doc.artifacts} results · {doc.accepted} accepted{byPerson ? ` (${byPerson} by a reviewer)` : ''} · {doc.review_required} pending{rejected ? ` · ${rejected} rejected` : ''}</span>
          {doc.review_required > 0 ? <Link className="pf-todo" to="/quality/review">Open Review<Icon name="arrow" size={13} /></Link> : null}</div>
        <div className="pf-head__meta"><span className="pf-muted">asset_id</span><IdChip value={doc.asset_id} /></div>
      </header>
      <div className="pf-grid pf-grid--doc">
        <div className="pf-main">
          {section('Document summary', 'document.type · document.summary · M06', (
            <div className="pf-body">
              <div className="pf-item"><span className="pf-muted">Document type</span><b>{artifactText(doc.document_type) || '—'}</b>{doc.document_type ? <StatusTag item={doc.document_type} /> : null}</div>
              <div className="pf-item pf-item--top"><span className="pf-muted">Summary</span>{doc.summary ? <StatusTag item={doc.summary} /> : null}</div>
              <p>{artifactText(doc.summary) || 'No summary yet.'}</p>
              {doc.summary?.disposition === 'REVIEW_REQUIRED' ? <span className="pf-muted">Model-generated summary, not yet reviewed — a short evidence line, not the full text.</span> : null}
            </div>
          ))}
          {section('Subject', null, <>{doc.topics.map(topic => <div key={topic.artifact_id} className="pf-row"><b>{artifactText(topic)}</b><span className="pf-muted">{provenanceOf(topic)}</span><StatusTag item={topic} /></div>)}{doc.topics.length === 0 ? <p className="pf-muted pf-pad">No topics yet.</p> : null}</>)}
          {section('Claims', null, <>{doc.claims.map(claim => <div key={claim.artifact_id} className="pf-row"><b>{claim.details.predicate ?? claim.semantic_key}{claim.details.polarity ? ` · ${claim.details.polarity}` : ''}</b><span className="pf-muted">{provenanceOf(claim)}</span><StatusTag item={claim} /></div>)}{doc.claims.length === 0 ? <p className="pf-muted pf-pad">No claims yet.</p> : null}</>)}
        </div>
        <section className="pf-card" aria-label="Document mentions"><div className="pf-card__head"><h2>Document mentions</h2><span>values · linked entities</span></div>
          <div className="pf-mentions"><div className="pf-mrow pf-mrow--head"><span>Line</span><span>Value</span><span>Linked entity</span></div>
            {mentions.map((mention, index) => {
              const linked = mention.linked?.length ? mention.linked : mention.via_entity ? [mention.via_entity] : [];
              return <div key={index} className="pf-mrow"><span className="pr-mono-md">{mention.line ?? '—'}</span><span title={mention.text ?? undefined}>{mention.identifier ?? mention.text ?? '—'}</span>
                <span>{linked.length ? linked.map(entity => <Link key={entity.entity_id} className="pf-ent" to={`/outputs/entities/${encodeURIComponent(entity.entity_id)}`}>{entity.title}<Icon name="arrow" size={11} /></Link>) : <span className="pf-muted">not linked</span>}</span></div>;
            })}
            {mentions.length === 0 ? <p className="pf-muted pf-pad">This document has no mentions yet.</p> : null}</div>
          <div className="pf-foot"><Link to="/outputs/chunks">Open chunk results<Icon name="arrow" size={13} /></Link></div></section>
      </div>
    </>
  );
}

export function ProfilePage() {
  const {entityId, assetId} = useParams();
  return (
    <div className="pf">
      <div className="pf-top"><span className="dp-overline">Outputs · {assetId ? 'Document profile' : '360° Profile'}</span><SearchBox /></div>
      {assetId ? <DocumentView key={assetId} id={assetId} /> : entityId ? <EntityView key={entityId} id={entityId} /> : null}
    </div>
  );
}
