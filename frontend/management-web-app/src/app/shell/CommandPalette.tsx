import {useEffect, useMemo, useRef, useState, type KeyboardEvent} from 'react';
import {useNavigate} from 'react-router-dom';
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
  {id: 'act:new-source', name: 'Tạo nguồn mới', description: 'L5-M02 · Nguồn & Connector', icon: 'plus', to: '/sources/new'},
  {id: 'act:m05', name: 'Bắt đầu Entity Resolution', description: 'L5-M03 · Điều phối giai đoạn · chọn ≥ 2 nguồn', icon: 'sparkles', to: '/pipeline/stages?stage=m05'},
  {id: 'act:m08', name: 'Chạy M08 cho run…', description: 'L5-M03 · Điều phối giai đoạn · Kiểm định chất lượng', icon: 'play', to: '/pipeline/stages?stage=m08'},
  {id: 'act:review', name: 'Mở Review Workspace', description: 'L5-M05 · hàng đợi M05 và M08', icon: 'clip', to: '/quality/review'},
];

function idRows(raw: string): PaletteRow[] {
  const id = raw.toLowerCase();
  const short = shortId(id);
  return [
    {id: 'id:run', name: `Mở Run ${short}`, description: `Processing Run · ${id}`, icon: 'playc', to: `/pipeline/runs/${id}`, keys: ['↵']},
    {id: 'id:manifest', name: `Mở Manifest ${short}`, description: 'Manifest M08 · chi tiết niêm phong', icon: 'pkg', to: `/catalog/manifests/${id}`},
    {id: 'id:source', name: `Mở Nguồn ${short}`, description: 'Nguồn dữ liệu Layer 1', icon: 'db', to: `/sources/${id}`},
    {id: 'id:audit', name: 'Tra correlation ID trong Audit', description: 'L5-M07 · Audit & Activity', icon: 'hash', to: `/audit?correlation_id=${encodeURIComponent(id)}`},
  ];
}

export function CommandPalette({onClose}: {onClose: () => void}) {
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState(0);
  useEffect(() => { inputRef.current?.focus(); }, []);

  const groups = useMemo(() => {
    const text = query.trim();
    if (UUID.test(text)) return [{title: 'Đi tới theo ID', rows: idRows(text)}];
    const needle = text.toLowerCase();
    const matches = (row: PaletteRow) => !needle || `${row.name} ${row.description}`.toLowerCase().includes(needle);
    const pages: PaletteRow[] = NAV_ITEMS.map(item => ({id: `page:${item.key}`, name: item.label, description: `${item.screen} · ${item.path}`, icon: item.icon, to: item.path}));
    return [{title: 'Trang', rows: pages.filter(matches)}, {title: 'Hành động', rows: ACTIONS.filter(matches)}].filter(group => group.rows.length > 0);
  }, [query]);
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
            placeholder="Tìm trang, hành động, hoặc dán ID…"
            aria-label="Command Palette"
            role="combobox"
            aria-expanded="true"
            aria-controls="dp-palette-list"
            aria-activedescendant={rows[selected] ? `dp-pal-${rows[selected].id}` : undefined}
          />
          <kbd className="dp-kbd">Esc</kbd>
        </div>
        <div className="dp-palette__list" id="dp-palette-list" role="listbox" aria-label="Kết quả">
          {rows.length === 0 ? <div className="dp-palette__empty">Không có kết quả cho “{query}”</div> : null}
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
          <span><kbd className="dp-kbd">↑</kbd><kbd className="dp-kbd">↓</kbd>Chọn</span>
          <span><kbd className="dp-kbd">Enter</kbd>Mở</span>
          <span><kbd className="dp-kbd">Esc</kbd>Đóng</span>
          <span style={{flex: 1}} />
          <span style={{color: 'var(--color-text-tertiary)'}}>Mẹo: dán UUID để đi tới theo ID</span>
        </div>
      </div>
    </div>
  );
}
