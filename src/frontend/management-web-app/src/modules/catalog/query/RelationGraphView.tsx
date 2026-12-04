import type {KeyboardEvent} from 'react';
import type {RelationGraph} from './resultView';

const WIDTH = 680;
const NODE_W = 210;
const NODE_H = 46;
const GAP = 14;
const PAD = 12;
const TYPE_TONE: Record<string, string> = {CUSTOMER: 'customer', ORDER: 'order', TICKET_COMPLAINT: 'ticket', DOCUMENT_MENTION: 'document'};

function Node({x, y, type, typeLabel, name, anchor}: {x: number; y: number; type: string; typeLabel: string; name: string; anchor?: boolean}) {
  return (
    <g transform={`translate(${x} ${y})`} className={`kq-graph__node kq-graph__node--${TYPE_TONE[type] ?? 'other'}${anchor ? ' is-anchor' : ''}`}>
      <rect width={NODE_W} height={NODE_H} rx={8} />
      <rect width={5} height={NODE_H} rx={2} className="kq-graph__strip" />
      <text x={16} y={18} className="kq-graph__type">{typeLabel}</text>
      <text x={16} y={35} className="kq-graph__name">{name.length > 26 ? `${name.slice(0, 25)}…` : name}</text>
    </g>
  );
}

/**
 * The graph part of an answer drawn as a star: the asked entity on the left, every linked entity
 * on the right, one labelled arrow per relation. Selecting a neighbour marks it in the list below.
 */
export function RelationGraphView({graph, selected, onSelect}: {graph: RelationGraph; selected: number | null; onSelect: (index: number) => void}) {
  const count = graph.links.length;
  const height = Math.max(NODE_H + PAD * 2, count * (NODE_H + GAP) - GAP + PAD * 2);
  const anchorY = (height - NODE_H) / 2;
  const rightX = WIDTH - PAD - NODE_W;
  const key = (index: number) => (event: KeyboardEvent<SVGGElement>) => {
    if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onSelect(index); }
  };
  return (
    <figure className="kq-graph" aria-label={`Relation graph of ${graph.anchor.typeLabel.toLowerCase()} ${graph.anchor.name}`}>
      <svg viewBox={`0 0 ${WIDTH} ${height}`} width="100%" role="img" aria-label={`${graph.anchor.typeLabel} ${graph.anchor.name}: ${graph.links.map(link => `${link.relationLabel} ${link.node.typeLabel} ${link.node.name}`).join('; ')}`}>
        <defs>
          <marker id="kq-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" className="kq-graph__head" /></marker>
        </defs>
        {graph.links.map((link, index) => {
          const y = PAD + index * (NODE_H + GAP) + NODE_H / 2;
          const x1 = PAD + NODE_W, y1 = anchorY + NODE_H / 2, x2 = rightX;
          const mid = (x1 + x2) / 2;
          const on = selected === link.index;
          return (
            <g key={link.index} className={`kq-graph__edge${on ? ' is-on' : ''}`}>
              <path d={`M${x1} ${y1} C${mid} ${y1} ${mid} ${y} ${x2} ${y}`} fill="none" markerEnd={link.outgoing ? 'url(#kq-arrow)' : undefined} markerStart={link.outgoing ? undefined : 'url(#kq-arrow)'} />
              <text x={mid} y={(y1 + y) / 2 - 5} textAnchor="middle" className="kq-graph__rel">{link.relationLabel}</text>
            </g>
          );
        })}
        <Node x={PAD} y={anchorY} {...graph.anchor} anchor />
        {graph.links.map((link, index) => (
          <g key={link.index} role="button" tabIndex={0} aria-pressed={selected === link.index} aria-label={`${link.relationLabel} ${link.node.typeLabel} ${link.node.name}`}
            className={`kq-graph__pick${selected === link.index ? ' is-on' : ''}`} onClick={() => onSelect(link.index)} onKeyDown={key(link.index)}>
            <Node x={rightX} y={PAD + index * (NODE_H + GAP)} {...link.node} />
          </g>
        ))}
      </svg>
      <figcaption>Click an object to highlight it in the list below — open its profile from there.</figcaption>
    </figure>
  );
}
