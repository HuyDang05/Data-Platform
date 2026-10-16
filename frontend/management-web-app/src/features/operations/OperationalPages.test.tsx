import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {render, screen} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {expect, it, vi} from 'vitest';
import {ApprovalListPage, AssetExplorerPage, AuditPage, RunListPage} from './OperationalPages';

vi.mock('../../api/management', () => ({
  getAssets: vi.fn().mockResolvedValue({items: []}),
  getRuns: vi.fn().mockResolvedValue({items: []}),
  getCandidates: vi.fn().mockResolvedValue({items: []}),
  getAudit: vi.fn().mockResolvedValue({items: []}),
}));

function renderPage(page: React.ReactNode) {
  return render(<MemoryRouter><QueryClientProvider client={new QueryClient()}>{page}</QueryClientProvider></MemoryRouter>);
}

it.each([
  [<AssetExplorerPage/>, 'Tài sản & mô hình dữ liệu', 'Chưa có tài sản được discovery'],
  [<RunListPage/>, 'Vận hành / Runs', 'Chưa có run'],
  [<ApprovalListPage/>, 'Phê duyệt publication', 'Không có candidate chờ duyệt'],
  [<AuditPage/>, 'Nhật ký kiểm toán', 'Chưa có audit event'],
])('renders operational empty states', async (page, heading, empty) => {
  renderPage(page);
  expect(screen.getByRole('heading', {name: heading})).toBeInTheDocument();
  expect(await screen.findByText(empty)).toBeInTheDocument();
});
