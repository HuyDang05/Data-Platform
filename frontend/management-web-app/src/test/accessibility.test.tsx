import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {render} from '@testing-library/react';
import axe from 'axe-core';
import {expect, it, vi} from 'vitest';
import {DashboardPage} from '../features/dashboard/DashboardPage';

vi.mock('../api/management', () => ({getDashboard: vi.fn().mockResolvedValue({connector_count: 15, available_connector_count: 0, source_summary: {status: 'UNAVAILABLE'}, run_summary: {status: 'UNAVAILABLE'}})}));

it('has no serious or critical accessibility violations on the dashboard', async () => {
  const {container, findByRole} = render(<QueryClientProvider client={new QueryClient()}><DashboardPage /></QueryClientProvider>);
  await findByRole('heading', {name: 'Tổng quan nền tảng'});
  const result = await axe.run(container);
  expect(result.violations.filter((item) => ['serious', 'critical'].includes(item.impact || ''))).toEqual([]);
}, 15_000);
