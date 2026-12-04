import {useEffect, useMemo, useRef, useState, type KeyboardEvent} from 'react';
import {useNavigate} from 'react-router-dom';
import {useSession} from '../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../shared/ui/Icon';
import {NAV_ITEMS, shortId} from './navigation';

interface PaletteRow {
  id: string;
  name: string;
  description: string;
  icon: IconName;
  to: string;
  keys?: string[];
}

const UUID = /^[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}$/i;

/** Actions only navigate to the screen that owns the command (writes always confirm there). */
const ACTIONS: PaletteRow[] = [
  {id: 'act:new-source', name: 'Create source', description: 'Sources', icon: 'plus', to: '/sources/new'},
  {id: 'act:m05', name: 'Start entity resolution', description: 'Stage orchestration · pick from 2 sources', icon: 'sparkles', to: '/pipeline/stages?stage=m05'},
  {id: 'act:m08', name: 'Run quality review…', description: 'Stage Orchestration', icon: 'play', to: '/pipeline/stages?stage=m08'},
  {id: 'act:review', name: 'Open Review', description: 'Review queue', icon: 'clip', to: '/quality/review'},
];

function idRows(raw: string): PaletteRow[] {
  const id = raw.toLowerCase();
  const short = shortId(id);
  return [
    {id: 'id:run', name: `Open processing run ${short}`, description: id, icon: 'playc', to: `/pipeline/runs/${id}`, keys: ['↵']},
    {id: 'id:manifest', name: `Open manifest ${short}`, description: 'Data Catalog', icon: 'pkg', to: `/catalog/manifests/${id}`},
    {id: 'id:source', name: `Open Sources ${short}`, description: 'Sources', icon: 'db', to: `/sources/${id}`},
    {id: 'id:audit', name: 'Look up request ID in audit log', description: 'Audit Log', icon: 'hash', to: `/audit?correlation_id=${encodeURIComponent(id)}`},
  ];
}

export function CommandPalette({onClose}: {onClose: () => void}) {
  const navigate = useNavigate();
  const {canView, isAdmin} = useSession();
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState(0);
  useEffect(() => { inputRef.current?.focus(); }, []);

  const groups = useMemo(() => {
    const text = query.trim();
    if (UUID.test(text)) return [{title: 'Go to ID', rows: idRows(text)}];
    const needle = text.toLowerCase();
    const matches = (row: PaletteRow) => !needle || `${row.name} ${row.description}`.toLowerCase().includes(needle);
    const pages: PaletteRow[] = NAV_ITEMS
      .filter(item => (item.adminOnly ? isAdmin : canView(item.key)))
      .map(item => ({id: `page:${item.key}`, name: item.label, description: item.path, icon: item.icon, to: item.path}));
    return [{title: 'Pages', rows: pages.filter(matches)}, {title: 'Actions', rows: ACTIONS.filter(matches)}].filter(group => group.rows.length > 0);
  }, [query, canView, isAdmin]);
  const rows = groups.flatMap(group => group.rows);

  const open = (row: PaletteRow | undefined) => {
    if (!row) return;
    onClose();
    navigate(row.to);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'ArrowDown') { event.preventDefault(); setSelected(index => Math.min(rows.length - 1, index + 1)); }
    else if (event.key === 'ArrowUp') { event.preventDefault(); setSelected(index => Math.max(0, index - 1)); }
    else if (event.key === 'Enter') { event.preventDefault(); open(rows[selected]); }
    else if (event.key === 'Escape') { event.preventDefault(); onClose(); }
  };

  let index = -1;
  return (
    <div className="dp-modal-layer dp-modal-layer--palette" onClick={onClose}>
      <div className="dp-palette" role="dialog" aria-modal="true" aria-label="Command Palette" onClick={event => event.stopPropagation()}>
        <div className="dp-palette__input">
          <Icon name="search" size={18} />
          <input
            ref={inputRef}
            value={query}
            onChange={event => { setQuery(event.target.value); setSelected(0); }}
            onKeyDown={onKeyDown}
            placeholder="Search pages, actions, or paste an ID…"
            aria-label="Command Palette"
            role="combobox"
            aria-expanded="true"
            aria-controls="dp-palette-list"
            aria-activedescendant={rows[selected] ? `dp-pal-${rows[selected].id}` : undefined}
          />
          <kbd className="dp-kbd">Esc</kbd>
        </div>
        <div className="dp-palette__list" id="dp-palette-list" role="listbox" aria-label="Results">
          {rows.length === 0 ? <div className="dp-palette__empty">No results for “{query}”</div> : null}
          {groups.map(group => (
            <div className="dp-palette__group" key={group.title} role="group" aria-label={group.title}>
              <div className="dp-palette__group-title">{group.title}</div>
              {group.rows.map(row => {
                index += 1;
                const position = index;
                return (
                  <div
                    key={row.id}
                    id={`dp-pal-${row.id}`}
                    role="option"
                    aria-selected={position === selected}
                    className="dp-palette__row"
                    onMouseEnter={() => setSelected(position)}
                    onClick={() => open(row)}
                  >
                    <span className="dp-palette__icon"><Icon name={row.icon} size={15} /></span>
                    <span className="dp-palette__text"><strong>{row.name}</strong><span>{row.description}</span></span>
                    <span className="dp-palette__keys">{(row.keys ?? []).map(key => <kbd className="dp-kbd" key={key}>{key}</kbd>)}</span>
                  </div>
                );
              })}
            </div>
          ))}
        </div>
        <div className="dp-palette__foot">
          <span><kbd className="dp-kbd">↑</kbd><kbd className="dp-kbd">↓</kbd>Select</span>
          <span><kbd className="dp-kbd">Enter</kbd>Open</span>
          <span><kbd className="dp-kbd">Esc</kbd>Close</span>
          <span style={{flex: 1}} />
          <span style={{color: 'var(--color-text-tertiary)'}}>Tip: paste a UUID to jump to it</span>
        </div>
      </div>
    </div>
  );
}
