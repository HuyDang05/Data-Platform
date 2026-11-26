import {cleanup, render, waitFor} from '@testing-library/react';
import axe from 'axe-core';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../app/providers';
import {routes} from '../app/router';
import {resetSession} from '../shared/api';

/**
 * Axe over every screen of the Control Plane (spec rule: an axe check per screen).
 * Two backend states are exercised per route: "not configured" (503) and "empty" (200 `{}`/`[]`),
 * which together cover the loading, empty, error and NotConfigured renderings. Data-rich states
 * are covered by each module's own tests; here we only guard structure and ARIA of the shell + page.
 */
const SCREENS = [
  '/', '/settings',
  '/sources', '/sources/new', '/sources/connectors', '/sources/connectors/postgres', '/sources/assets', '/sources/runs', '/sources/approvals', '/sources/src-1',
  '/pipeline', '/pipeline/runs', '/pipeline/runs/run-1', '/pipeline/stages',
  '/outputs/entities', '/outputs/entities/ent-1', '/outputs/documents/asset-1', '/outputs/semantics', '/outputs/chunks',
  '/quality', '/quality/reports/rep-1', '/quality/review',
  '/catalog', '/catalog/manifests/m-1', '/catalog/lineage', '/catalog/storage', '/catalog/query',
  '/monitoring/health', '/monitoring/alerts', '/governance/policies', '/audit',
];

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});
const STATES: Record<string, () => Response> = {
  'not configured (503)': () => json({code: 'L2_RUNTIME_NOT_CONFIGURED', message: 'Chưa cấu hình', correlation_id: 'c-1'}, 503),
  'empty (200)': () => json({}),
};

beforeEach(() => { localStorage.clear(); sessionStorage.clear(); resetSession(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe.each(Object.entries(STATES))('accessibility — %s', (_name, respond) => {
  it.each(SCREENS)('%s has no serious or critical axe violations', async (path) => {
    vi.stubGlobal('fetch', vi.fn(async () => respond()));
    const router = createMemoryRouter(routes, {initialEntries: [path]});
    const {container} = render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
    try {
      // screens are lazy chunks: the first import of a heavy one can take several seconds in jsdom
      await waitFor(() => expect(container.querySelector('h1')).not.toBeNull(), {timeout: 20_000});
    } catch {
      throw new Error(`no <h1> on ${path}; page text: ${(container.querySelector('main')?.textContent ?? container.textContent ?? '').slice(0, 200)}`);
    }
    // let the first round of queries settle so error / empty states are what axe sees
    await new Promise((resolve) => setTimeout(resolve, 50));
    const result = await axe.run(container, {rules: {'color-contrast': {enabled: false}}});
    const serious = result.violations.filter((item) => ['serious', 'critical'].includes(item.impact ?? ''));
    if (serious.length) {
      throw new Error(serious.map((item) => `${item.id} (${item.impact}): ${item.nodes.slice(0, 2).map((n) => `${n.target.join(' ')} → ${n.failureSummary?.split('\n').slice(0, 2).join(' ')}`).join(' | ')}`).join('\n'));
    }
  }, 40_000);
});
