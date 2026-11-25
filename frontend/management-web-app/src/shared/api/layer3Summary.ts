import type {Layer3Status} from './schemas';

/** One-line health of Layer 3 derived from `GET /layer3/status` (capability + store health + integrity). */
export function layer3Summary(status: Layer3Status | undefined) {
  if (!status) return null;
  const stores = Object.entries(status.store_health);
  const up = stores.filter(([, state]) => state === 'UP').length;
  const code = status.capability !== 'AVAILABLE'
    ? status.capability
    : up === stores.length && status.integrity_failures === 0 ? 'AVAILABLE' : 'DEGRADED';
  const lagMs = status.publish_to_current_lag_ms ?? null;
  return {code, up, total: stores.length, stores, lagMs, integrity: status.integrity_failures};
}
