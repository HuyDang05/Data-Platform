/**
 * Browser-local UI preferences of the Control Plane (G-03 Settings): table density, polling
 * cadence per page kind and whether polling pauses in a hidden tab. Nothing here is sent to
 * the gateway; it only changes how this browser renders and how often it asks.
 */

export type Density = 'compact' | 'comfortable';

export interface UiPreferences {
  density: Density;
  /** Running pages: runs, queues, overview (spec §12: 5 s). */
  runningSeconds: number;
  /** Stage progress bars / orchestration (spec §12: M08 3 s). */
  progressSeconds: number;
  /** Static pages: catalog, policy, audit (spec §12: 30 s). */
  staticSeconds: number;
  pauseWhenHidden: boolean;
}

export const INTERVAL_OPTIONS = {
  runningSeconds: [3, 5, 10, 15],
  progressSeconds: [1, 3, 5, 10],
  staticSeconds: [15, 30, 60, 120],
} as const;

export const DEFAULT_PREFERENCES: UiPreferences = Object.freeze({
  density: 'compact',
  runningSeconds: 5,
  progressSeconds: 3,
  staticSeconds: 30,
  pauseWhenHidden: true,
});

const STORAGE_KEY = 'dp.control-plane.preferences.v1';

function pick<K extends keyof typeof INTERVAL_OPTIONS>(key: K, value: unknown): number {
  const allowed: readonly number[] = INTERVAL_OPTIONS[key];
  return typeof value === 'number' && allowed.includes(value) ? value : DEFAULT_PREFERENCES[key];
}

function normalize(value: unknown): UiPreferences {
  const raw = value && typeof value === 'object' ? (value as Record<string, unknown>) : {};
  return {
    density: raw.density === 'comfortable' ? 'comfortable' : 'compact',
    runningSeconds: pick('runningSeconds', raw.runningSeconds),
    progressSeconds: pick('progressSeconds', raw.progressSeconds),
    staticSeconds: pick('staticSeconds', raw.staticSeconds),
    pauseWhenHidden: typeof raw.pauseWhenHidden === 'boolean' ? raw.pauseWhenHidden : DEFAULT_PREFERENCES.pauseWhenHidden,
  };
}

function readStored(): UiPreferences {
  try {
    const stored = globalThis.localStorage?.getItem(STORAGE_KEY);
    return stored ? normalize(JSON.parse(stored)) : DEFAULT_PREFERENCES;
  } catch {
    return DEFAULT_PREFERENCES;
  }
}

let current: UiPreferences = readStored();
const listeners = new Set<() => void>();

export function getPreferences(): UiPreferences {
  return current;
}

export function setPreferences(next: UiPreferences): void {
  current = normalize(next);
  try {
    globalThis.localStorage?.setItem(STORAGE_KEY, JSON.stringify(current));
  } catch {
    // Blocked storage: the preferences still apply to this tab.
  }
  listeners.forEach(listener => listener());
}

export function subscribePreferences(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
