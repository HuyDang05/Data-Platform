import {useState} from 'react';
import {Icon} from '../../../shared/ui/Icon';
import type {Dossier, RelationGroup} from './answer.model';
import {DossierView, type AnswerActions} from './DossierView';
import {RelationGraphView} from './RelationGraphView';
import type {RelationGraph} from './resultView';
import type {ArtifactRef} from './useOrigins';

const TONE: Record<string, string> = {CUSTOMER: 'customer', ORDER: 'order', TICKET_COMPLAINT: 'ticket', DOCUMENT_MENTION: 'document'};
const OPEN_LABEL: Record<string, string> = {CUSTOMER: 'Open customer profile', ORDER: 'Open order profile', TICKET: 'Open ticket'};

/** The relation map: who/what the asked entity is linked to, each neighbour one click from its dossier. */
export function RelationsView({anchor, groups, dossier, artifacts, actions}: {
  anchor: {id: string; type: string; code: string | null} | null; groups: RelationGroup[]; dossier: Dossier | null; artifacts: readonly ArtifactRef[]; actions: AnswerActions;
}) {
  const [selected, setSelected] = useState<number | null>(null);
  const items = groups.flatMap(group => group.items);
  if (!anchor || !items.length) {
    return (
      <div className="kq-rel">
        <p className="kq-rel__none"><Icon name="info" size={14} />The knowledge graph has no relations for this object in the selected sources.</p>
        {dossier ? <DossierView dossier={dossier} actions={actions} artifacts={artifacts} compact /> : null}
      </div>
    );
  }
  const graph: RelationGraph = {
    anchor: {id: anchor.id, type: anchor.type, typeLabel: dossier?.typeLabel ?? anchor.type, name: anchor.code ?? anchor.id.slice(0, 14)},
    links: items.map(item => ({
      node: {id: item.id, type: item.type, typeLabel: item.typeLabel, name: item.code ?? (item.type === 'DOCUMENT_MENTION' ? 'chunks in Drive documents' : item.id.slice(0, 14))},
      relation: item.relation, relationLabel: item.relationLabel, outgoing: item.outgoing, index: item.index,
    })),
  };
  return (
    <div className="kq-rel">
      <RelationGraphView graph={graph} selected={selected} onSelect={setSelected} />
      <div className="kq-rel__groups">
        {groups.map(group => (
          <section key={group.relation} className="kq-rel__group" aria-label={group.title}>
            <h4>{group.title} <i>{group.items.length}</i></h4>
            <ul>
              {group.items.map(item => (
                <li key={item.index} className={`kq-nb kq-nb--${TONE[item.type] ?? 'other'}${selected === item.index ? ' is-on' : ''}`}>
                  <span className="kq-nb__t"><i>{item.typeLabel}</i><b>{item.code ?? (item.type === 'DOCUMENT_MENTION' ? 'Mentioned in documents' : item.id.slice(0, 16))}</b></span>
                  <span className="kq-nb__rel">{item.outgoing ? `${anchor.code ?? 'Target'} ${item.relationLabel.toLowerCase()}` : item.relationLabel}</span>
                  <span style={{flex: 1}} />
                  <button type="button" className="kq-ref" title="View raw result and evidence for this relation" onClick={() => actions.reveal(item.index)}>#{item.index + 1}</button>
                  {item.kind && item.code ? (
                    <button type="button" className="dp-btn dp-btn--sm" onClick={() => actions.explore(item.kind!, item.code!)}>{OPEN_LABEL[item.kind] ?? 'Open profile'}<Icon name="chevRight" size={12} /></button>
                  ) : item.type === 'DOCUMENT_MENTION' ? <span className="kq-nb__note">cross-source link Drive ↔ Mongo</span> : null}
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
      {dossier ? (
        <details className="kq-rel__dos">
          <summary>Profile of {dossier.typeLabel.toLowerCase()} {dossier.title}</summary>
          <DossierView dossier={dossier} actions={actions} artifacts={artifacts} compact />
        </details>
      ) : null}
    </div>
  );
}
