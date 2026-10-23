import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {render} from '@testing-library/react';
import axe from 'axe-core';
import {expect, it, vi} from 'vitest';
import {DashboardPage} from '../features/dashboard/DashboardPage';

vi.mock('../api/management', () => ({getDashboard: vi.fn().mockResolvedValue({
  connector_count: 15,
  available_connector_count: 2,
  source_summary: {status: 'AVAILABLE', total: 0, by_lifecycle: {}},
  run_summary: {status: 'AVAILABLE', total: 0, by_state: {}},
  asset_summary: {status: 'AVAILABLE', total: 0, by_eligibility: {}},
  approval_summary: {status: 'AVAILABLE', awaiting_review: 0},
  platform_health: {status: 'AVAILABLE', health: 'DEGRADED'},
  recent_activity: [],
})}));

it('has no serious or critical accessibility violations on the dashboard', async () => {
  const {container, findByRole} = render(<QueryClientProvider client={new QueryClient()}><DashboardPage /></QueryClientProvider>);
  await findByRole('heading', {name: 'Tổng quan nền tảng'});
  const result = await axe.run(container);
  expect(result.violations.filter((item) => ['serious', 'critical'].includes(item.impact || ''))).toEqual([]);
}, 15_000);
