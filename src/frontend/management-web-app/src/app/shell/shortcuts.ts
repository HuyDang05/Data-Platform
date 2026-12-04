/**
 * Global keyboard shortcuts of the shell (listed verbatim on G-03 Settings). Ignored while the
 * user types in a field, except Ctrl/⌘ K which always opens the palette.
 */

export interface Shortcut {
  keys: readonly string[];
  /** Two-key sequence (G then P) rather than a chord. */
  sequence?: boolean;
  description: string;
}

const MOD = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform ?? '') ? '⌘' : 'Ctrl';

export const SHORTCUTS: readonly Shortcut[] = [
  {keys: [MOD, 'K'], description: 'Open search'},
  {keys: ['/'], description: 'Focus filter'},
  {keys: ['G', 'P'], sequence: true, description: 'Go to Pipeline'},
  {keys: ['G', 'R'], sequence: true, description: 'Go to Review'},
  {keys: ['?'], description: 'Open keyboard shortcuts'},
];

export type ShortcutAction =
  | {kind: 'palette'}
  | {kind: 'escape'}
  | {kind: 'navigate'; to: string}
  | {kind: 'focus-filter'}
  | {kind: 'arm-g'}
  | null;

const SEQUENCE_TARGETS: Record<string, string> = {p: '/pipeline', r: '/quality/review'};

function isTyping(target: EventTarget | null): boolean {
  if (!target || typeof (target as HTMLElement).tagName !== 'string') return false;
  const element = target as HTMLElement;
  return ['INPUT', 'TEXTAREA', 'SELECT'].includes(element.tagName) || element.isContentEditable;
}

/** Pure mapping of one keydown to an action; `gArmed` = the previous key was a lone G. */
export function shortcutAction(event: Pick<KeyboardEvent, 'key' | 'metaKey' | 'ctrlKey' | 'altKey' | 'target'>, gArmed: boolean): ShortcutAction {
  // Chrome fires keydown without `key` for password-manager autofill: nothing to map then.
  if (typeof event.key !== 'string' || event.key === '') return null;
  const key = event.key.toLowerCase();
  if ((event.metaKey || event.ctrlKey) && key === 'k') return {kind: 'palette'};
  if (event.key === 'Escape') return {kind: 'escape'};
  if (event.metaKey || event.ctrlKey || event.altKey || isTyping(event.target)) return null;
  if (gArmed && SEQUENCE_TARGETS[key]) return {kind: 'navigate', to: SEQUENCE_TARGETS[key]};
  if (key === 'g') return {kind: 'arm-g'};
  if (event.key === '/') return {kind: 'focus-filter'};
  if (event.key === '?') return {kind: 'navigate', to: '/settings#keys'};
  return null;
}

/** Focus the page's filter: an explicit `[data-filter]` field, else the first search box. */
export function focusPageFilter(root: ParentNode = document): boolean {
  const field = root.querySelector<HTMLElement>('#main-content [data-filter], #main-content input[type="search"], #main-content input:not([type]), #main-content input[type="text"]');
  field?.focus();
  return Boolean(field);
}
