import {useState} from 'react';
import {Icon} from './Icon';
import './ui.css';

/** Page numbers to show: first, last, the current one and its neighbours, gaps as null. */
export function pageWindow(page: number, pages: number): (number | null)[] {
  const wanted = new Set([1, pages, page - 1, page, page + 1].filter(value => value >= 1 && value <= pages));
  const sorted = [...wanted].sort((a, b) => a - b);
  const out: (number | null)[] = [];
  sorted.forEach((value, index) => {
    if (index > 0 && value - sorted[index - 1]! > 1) out.push(null);
    out.push(value);
  });
  return out;
}

interface PagerProps {
  page: number;
  pageSize: number;
  total: number;
  onPage: (page: number) => void;
  /** What is being counted, e.g. "tài sản". */
  noun?: string;
}

/** "21–40 / 169 tài sản  ‹ 1 … 2 3 4 … 9 ›" — renders nothing when everything fits on one page. */
export function Pager({page, pageSize, total, onPage, noun}: PagerProps) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (total <= pageSize) return null;
  const from = (page - 1) * pageSize + 1;
  const to = Math.min(total, page * pageSize);
  return (
    <nav className="dp-pager" aria-label="Pagination">
      <span className="dp-pager__range">{from.toLocaleString('en-GB')}–{to.toLocaleString('en-GB')} / {total.toLocaleString('en-GB')}{noun ? ` ${noun}` : ''}</span>
      <span className="dp-pager__pages">
        <button type="button" className="dp-pager__btn" aria-label="Previous page" disabled={page <= 1} onClick={() => onPage(page - 1)}><Icon name="chevLeft" size={14} /></button>
        {pageWindow(page, pages).map((value, index) => value === null
          ? <span key={`gap-${index}`} className="dp-pager__gap" aria-hidden="true">…</span>
          : <button key={value} type="button" className={`dp-pager__btn${value === page ? ' is-on' : ''}`} aria-label={`Page ${value}`} aria-current={value === page ? 'page' : undefined} onClick={() => onPage(value)}>{value}</button>)}
        <button type="button" className="dp-pager__btn" aria-label="Next page" disabled={page >= pages} onClick={() => onPage(page + 1)}><Icon name="chevRight" size={14} /></button>
      </span>
    </nav>
  );
}

/**
 * Client-side paging of an already loaded list. The page goes back to 1 whenever `resetKey`
 * changes (a new filter or search) and is clamped when the list shrinks.
 */
export function usePaged<T>(items: readonly T[], pageSize: number, resetKey: unknown = '') {
  const [page, setPage] = useState(1);
  const [key, setKey] = useState(resetKey);
  if (key !== resetKey) { setKey(resetKey); setPage(1); }
  const pages = Math.max(1, Math.ceil(items.length / pageSize));
  const current = Math.min(page, pages);
  return {
    page: current,
    items: items.slice((current - 1) * pageSize, current * pageSize),
    pager: {page: current, pageSize, total: items.length, onPage: setPage},
  };
}
