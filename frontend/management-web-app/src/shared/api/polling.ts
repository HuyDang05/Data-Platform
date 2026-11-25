import {getPreferences} from '../preferences/preferences';

/**
 * Polling cadence of the Control Plane (TanStack Query `refetchInterval`), spec §12:
 * running pages 5 s, M08 progress 3 s, M05–M07 progress 5–10 s, static pages 30 s, health
 * 10 s; never in a background tab; stop once the observed state is terminal.
 */

/**
 * Intervals in ms. Running / progress / static follow the G-03 preferences (read on every
 * access, so a saved change applies the next time a query's options are built); health stays
 * fixed at 10 s because the shell status depends on it.
 */
export const POLL = {
  get running() { return getPreferences().runningSeconds * 1000; },
  get m08Progress() { return getPreferences().progressSeconds * 1000; },
  get stageProgress() { return getPreferences().runningSeconds * 1000; },
  get slowStageProgress() { return getPreferences().runningSeconds * 2000; },
  health: 10_000,
  get static() { return getPreferences().staticSeconds * 1000; },
};

export const TERMINAL_STATES = new Set([
  'SUCCEEDED',
  'FAILED',
  'CANCELLED',
  'QUARANTINED',
  'COMPLETED',
  'EXPIRED',
  'PARTIAL',
  'REJECTED',
  'REBUILD_NOT_POSSIBLE',
]);

export function isTerminal(state: string | null | undefined): boolean {
  return state != null && TERMINAL_STATES.has(state);
}

/** `refetchInterval` that keeps polling only while `stateOf(data)` is not terminal. */
export function pollWhileActive<T>(
  stateOf: (data: T) => string | null | undefined,
  interval: number = POLL.running,
): (query: {state: {data: T | undefined}}) => number | false {
  return query => {
    const data = query.state.data;
    if (data === undefined) return interval;
    return isTerminal(stateOf(data)) ? false : interval;
  };
}

/** Shared defaults for every polled query (spread per call: the getter reads the preference). */
export const POLLING_DEFAULTS = {
  get refetchIntervalInBackground() { return !getPreferences().pauseWhenHidden; },
};
