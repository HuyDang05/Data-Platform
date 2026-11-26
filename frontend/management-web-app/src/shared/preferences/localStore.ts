/**
 * Per-viewer conveniences kept in this browser only (query history, today's review counter).
 * Never business data: nothing here is sent to the gateway, and every access is wrapped because
 * storage can be blocked (private window, cleared site data). Keys are scoped by organization and
 * principal so switching the session identity in Settings does not mix two people's history.
 */

const PREFIX = 'dp.control-plane.';

export const scopedKey = (name: string, organizationId: string, principalId: string) => `${PREFIX}${name}:${organizationId}:${principalId}`;

export function readJson<T>(key: string, fallback: T, accept: (value: unknown) => value is T): T {
  try {
    const raw = globalThis.localStorage?.getItem(key);
    if (!raw) return fallback;
    const parsed: unknown = JSON.parse(raw);
    return accept(parsed) ? parsed : fallback;
  } catch {
    return fallback;
  }
}

export function writeJson(key: string, value: unknown): void {
  try {
    globalThis.localStorage?.setItem(key, JSON.stringify(value));
  } catch {
    // Storage blocked or full: the page keeps working with in-memory state.
  }
}

/** Local calendar day (yyyy-mm-dd) so "hôm nay" resets at local midnight. */
export function localDay(at: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${at.getFullYear()}-${pad(at.getMonth() + 1)}-${pad(at.getDate())}`;
}

interface DayCount {day: string; count: number}
const isDayCount = (value: unknown): value is DayCount =>
  !!value && typeof value === 'object' && typeof (value as DayCount).day === 'string' && Number.isInteger((value as DayCount).count) && (value as DayCount).count >= 0;

/** Count for today; a count stored on an earlier day reads as 0. */
export function readDayCount(key: string, today = localDay()): number {
  const stored = readJson<DayCount>(key, {day: today, count: 0}, isDayCount);
  return stored.day === today ? stored.count : 0;
}
export function writeDayCount(key: string, count: number, today = localDay()): void {
  writeJson(key, {day: today, count});
}
