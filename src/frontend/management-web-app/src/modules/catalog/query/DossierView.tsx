import {Icon} from '../../../shared/ui/Icon';
import type {BusinessCode, Dossier, Kind} from './answer.model';
import {originKey, useOrigins, type ArtifactRef} from './useOrigins';
import {OriginLine} from './OriginLine';

export interface AnswerActions {
  /** Open another entity's dossier (STRUCTURED lookup of a business code). */
  explore: (kind: Kind, code: string) => void;
  /** Ask about the same subject in another mode (GRAPH / LINEAGE, or HYBRID over documents). */
  switchMode: (mode: 'GRAPH' | 'LINEAGE' | 'STRUCTURED' | 'HYBRID', kind: Kind | null, code: string) => void;
  /** Show result #index in the audit panel. */
  reveal: (index: number) => void;
  sourceName: (scopeKey: string | undefined) => string;
}

const AVATAR: Record<string, string> = {CUSTOMER: 'customer', ORDER: 'order', TICKET: 'ticket'};
const initials = (text: string) => text.split(/\s+/).filter(Boolean).slice(-2).map(word => word[0]!.toUpperCase()).join('') || '?';

export function CodeChip({code, onOpen}: {code: BusinessCode; onOpen?: (kind: Kind, code: string) => void}) {
  if (!code.kind || !onOpen) return <span className="kq-code" title={code.label}><i>{code.label}</i>{code.code}</span>;
  return (
    <button type="button" className="kq-code kq-code--open" aria-label={`Open ${code.label.toLowerCase()} profile ${code.code}`} title={`Open profile ${code.label.toLowerCase()} ${code.code}`} onClick={() => onOpen(code.kind!, code.code)}>
      <i>{code.label}</i>{code.code}<Icon name="chevRight" size={11} />
    </button>
  );
}

const Ref = ({index, reveal}: {index: number; reveal: (index: number) => void}) => (
  <button type="button" className="kq-ref" title={`View raw result #${index + 1} and evidence`} onClick={() => reveal(index)}>#{index + 1}</button>
);
const Masked = () => <span className="kq-lock" title="Masked by policy"><Icon name="lock" size={11} />masked</span>;

/** The dossier of one entity: identity, key figures, grouped fields, merged source records. */
export function DossierView({dossier, actions, artifacts, compact = false}: {dossier: Dossier; actions: AnswerActions; artifacts: readonly ArtifactRef[]; compact?: boolean}) {
  const origins = useOrigins(artifacts);
  const {kind, code} = dossier;
  // A fact already shown as a key figure is not repeated in the "derived" box.
  const derived = dossier.derived.filter(item => !dossier.stats.some(stat => stat.key === item.key));
  return (
    <section className={`kq-dos${compact ? ' is-compact' : ''}`} aria-label={`${dossier.typeLabel} profile ${dossier.title}`}>
      <div className="kq-hero">
        <span className={`kq-avatar kq-avatar--${AVATAR[kind ?? ''] ?? 'other'}`} aria-hidden="true">{kind === 'ORDER' ? <Icon name="pkg" size={20} /> : kind === 'TICKET' ? <Icon name="chat" size={20} /> : initials(dossier.title)}</span>
        <div className="kq-hero__id">
          <span className="kq-hero__type">{dossier.typeLabel}{dossier.entity ? <i title={dossier.entity.id}> · resolved entity v{dossier.entity.version ?? 1}</i> : null}</span>
          <h3>{dossier.title}</h3>
          <div className="kq-hero__meta">
            {code && code !== dossier.title ? <code>{code}</code> : null}
            {dossier.status ? <span className={`kq-pill kq-pill--${dossier.status.tone}`} title={dossier.status.raw}>{dossier.status.text}</span> : null}
            {dossier.badges.map(badge => <span key={badge} className="kq-pill">{badge}</span>)}
            {dossier.location ? <span className="kq-hero__loc"><Icon name="building" size={12} />{dossier.location}</span> : null}
          </div>
        </div>
        {kind && code && !compact ? (
          <div className="kq-hero__act">
            <button type="button" className="dp-btn dp-btn--sm" onClick={() => actions.switchMode('GRAPH', kind, code)}><Icon name="network" size={13} />View relations</button>
            <button type="button" className="dp-btn dp-btn--sm" onClick={() => actions.switchMode('LINEAGE', kind, code)}><Icon name="branch" size={13} />Trace origin</button>
          </div>
        ) : null}
      </div>

      {dossier.stats.length ? (
        <ul className="kq-stats" aria-label="Key metrics">
          {dossier.stats.map(stat => (
            <li key={stat.key} className={stat.tone === 'muted' ? 'is-muted' : undefined}>
              <span className="kq-stats__v">{stat.value}</span>
              <span className="kq-stats__l">{stat.label}</span>
              <span className="kq-stats__h">{stat.hint}{stat.index !== null ? <> · <Ref index={stat.index} reveal={actions.reveal} /></> : null}</span>
            </li>
          ))}
        </ul>
      ) : null}

      <div className="kq-dos__grid">
        {dossier.parties.map(party => (
          <section key={party.title} className="kq-box" aria-label={party.title}>
            <h4><Icon name="user" size={13} />{party.title}<Ref index={party.index} reveal={actions.reveal} /></h4>
            {party.name ? <b className="kq-box__name">{party.name}</b> : null}
            {party.code ? <CodeChip code={party.code} onOpen={actions.explore} /> : null}
            <dl>{party.lines.map(line => <div key={line.label}><dt>{line.label}</dt><dd>{line.masked ? <Masked /> : null}{line.text}</dd></div>)}</dl>
          </section>
        ))}
        {dossier.payment ? (
          <section className="kq-box" aria-label="Payment">
            <h4><Icon name="hash" size={13} />Payment<Ref index={dossier.payment.index} reveal={actions.reveal} /></h4>
            <dl className="kq-pay">
              {dossier.payment.rows.map(row => <div key={row.label} className={row.strong ? 'is-total' : undefined}><dt>{row.label}</dt><dd className={row.negative ? 'is-neg' : undefined}>{row.text}</dd></div>)}
              {dossier.payment.method ? <div><dt>Method</dt><dd>{dossier.payment.method}</dd></div> : null}
            </dl>
          </section>
        ) : null}
        {dossier.sections.map(section => (
          <section key={section.key} className="kq-box" aria-label={section.title}>
            <h4><Icon name={section.icon} size={13} />{section.title}</h4>
            <dl>
              {section.rows.map(row => (
                <div key={row.key}>
                  <dt>{row.label}</dt>
                  <dd>
                    {row.masked ? <Masked /> : null}
                    {row.differs ? <span className="kq-differs" title="Source records disagree">{row.differs.map(item => item.text).join(' / ')}<i>differs across records</i></span> : row.text}
                    <Ref index={row.index} reveal={actions.reveal} />
                  </dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
        {dossier.lines.length ? (
          <section className="kq-box kq-box--wide" aria-label="Line items">
            <h4><Icon name="pkg" size={13} />Items</h4>
            <table className="kq-lines">
              <thead><tr><th>Product</th><th>SL</th><th>Unit price</th><th>Amount</th></tr></thead>
              <tbody>{dossier.lines.map(line => <tr key={line.id || line.sku}><td><code>{line.sku}</code></td><td>{line.quantity}</td><td>{line.unitPrice}</td><td>{line.total}</td></tr>)}</tbody>
            </table>
          </section>
        ) : null}
      </div>

      {derived.length ? (
        <section className="kq-derived" aria-label="Inferred by the system">
          <h4><Icon name="sparkles" size={13} />Inferred by the system <i>Accepted semantic facts derived from resolved data — not present in the source records</i></h4>
          <ul>{derived.map(item => <li key={item.key}><b>{item.text}</b><span>{item.label}</span><i>{item.explanation}</i><Ref index={item.index} reveal={actions.reveal} /></li>)}</ul>
        </section>
      ) : null}

      {dossier.related.length ? (
        <div className="kq-related"><span>Related</span>{dossier.related.map(item => <CodeChip key={item.code} code={item} onOpen={actions.explore} />)}</div>
      ) : null}

      {dossier.records.length ? (
        <section className="kq-records" aria-label="Source records">
          <h4><Icon name="merge" size={13} />{dossier.records.length > 1 ? `${dossier.records.length} source records resolved into one entity ${dossier.typeLabel.toLowerCase()}` : 'Source records'}</h4>
          <table>
            <thead><tr><th>Records</th><th>Channel</th><th>Created</th><th>Updated</th><th>Source</th></tr></thead>
            <tbody>{dossier.records.map(record => (
              <tr key={record.subject}><td><code>{record.reference}</code> <Ref index={record.index} reveal={actions.reveal} /></td><td>{record.channel ?? '—'}</td><td>{record.created ?? '—'}</td><td>{record.updated ?? '—'}</td><td>{actions.sourceName(record.scopeKey)}</td></tr>
            ))}</tbody>
          </table>
          {artifacts.map(ref => <OriginLine key={originKey(ref)} origin={origins.get(originKey(ref))} />)}
        </section>
      ) : null}

      {dossier.technical.length && !compact ? (
        <details className="kq-techf"><summary>Technical fields of record ({dossier.technical.length})</summary>
          <dl>{dossier.technical.map(row => <div key={row.key}><dt>{row.label}</dt><dd>{row.differs ? row.differs.map(item => item.text).join(' / ') : row.text} <Ref index={row.index} reveal={actions.reveal} /></dd></div>)}</dl>
        </details>
      ) : null}
    </section>
  );
}
