import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {render, screen} from '@testing-library/react';
import type {ReactNode} from 'react';
import {MemoryRouter} from 'react-router-dom';
import {afterEach, describe, expect, it, vi} from 'vitest';

import * as management from '../../api/management';
import {Layer2OverviewPage, Layer2RunListPage} from './Layer2Pages';

vi.mock('../../api/management', () => ({
  controlLayer2Run: vi.fn(),
  getLayer2Entities: vi.fn(),
  getLayer2Overview: vi.fn(),
  getLayer2Run: vi.fn(),
  getLayer2RunAssets: vi.fn(),
  getLayer2RunOutputs: vi.fn(),
  getLayer2Runs: vi.fn(),
  getLayer2RunSteps: vi.fn(),
}));

function renderPage(page: ReactNode) {
  const client = new QueryClient({
    defaultOptions: {queries: {retry: false}},
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{page}</MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.clearAllMocks());

describe('Layer 2 management pages', () => {
  it('renders durable overview values and honest runtime states', async () => {
    vi.mocked(management.getLayer2Overview).mockResolvedValue({
      total_runs: 2,
      running_runs: 1,
      failed_runs: 0,
      completed_m01_m05_runs: 1,
      normalized_outputs: 4,
      entity_outputs: 0,
      needs_review: 0,
      runtime: {'L2-M01': 'AVAILABLE', 'L2-M03': 'NOT_REGISTERED', 'L2-M08': 'NOT_IMPLEMENTED'},
      completion_label: 'Hoàn thành phạm vi M01–M05',
    });

    renderPage(<Layer2OverviewPage />);

    expect(await screen.findByText('Tổng quan xử lý dữ liệu / Layer 2')).toBeInTheDocument();
    expect(screen.getByText('L2-M03 · Chưa đăng ký worker')).toBeInTheDocument();
    expect(screen.getByText('L2-M08 · Chưa triển khai')).toBeInTheDocument();
  });

  it('renders an API error without inventing results', async () => {
    vi.mocked(management.getLayer2Overview).mockRejectedValue(new Error('gateway unavailable'));

    renderPage(<Layer2OverviewPage />);

    expect(await screen.findByText('Không tải được dữ liệu Layer 2')).toBeInTheDocument();
    expect(screen.getByText('gateway unavailable')).toBeInTheDocument();
  });

  it('renders the empty processing-run state', async () => {
    vi.mocked(management.getLayer2Runs).mockResolvedValue({items: [], next_cursor: null});

    renderPage(<Layer2RunListPage />);

    expect(await screen.findByText('Chưa có Layer 2 processing run')).toBeInTheDocument();
  });
});
