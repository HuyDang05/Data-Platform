/**
 * Polling cadence of the Control Plane (TanStack Query `refetchInterval`), spec §12:
 * running pages 5 s, M08 progress 3 s, M05–M07 progress 5–10 s, static pages 30 s, health
 * 10 s; never in a background tab; stop once the observed state is terminal.
 */

export const POLL = {
  running: 5_000,
  m08Progress: 3_000,
  stageProgress: 5_000,
  slowStageProgress: 10_000,
  health: 10_000,
  static: 30_000,
} as const;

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

/** Shared defaults for every polled query. */
export const POLLING_DEFAULTS = {refetchIntervalInBackground: false} as const;
