import {useEffect} from 'react';

/** P00 toast rule: a toast hides itself after 6 s (the "Đóng" button still closes it at once). */
export const TOAST_MS = 6000;

/**
 * Clears `value` (sets it back to `empty`) `ms` after it last changed. `reset` must be a stable
 * setter such as the one returned by useState.
 */
export function useAutoDismiss<T>(value: T, reset: (next: T) => void, empty: T, ms = TOAST_MS) {
  useEffect(() => {
    if (value === empty || value == null || value === '') return undefined;
    const timer = setTimeout(() => reset(empty), ms);
    return () => clearTimeout(timer);
  }, [value, reset, empty, ms]);
}
