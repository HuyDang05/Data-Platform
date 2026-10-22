import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {beforeEach, expect, it, vi} from 'vitest';
import {SourceCreatePage} from './SourceCreatePage';

const {createSource, getConnectors} = vi.hoisted(() => ({
  createSource: vi.fn(),
  getConnectors: vi.fn(),
}));

vi.mock('../../api/management', () => ({createSource, getConnectors}));

const connector = {
  key: 'mongodb',
  name_en: 'MongoDB',
  provider: 'MongoDB Inc.',
  project_scope: 'THESIS_CORE' as const,
  runtime_status: 'AVAILABLE' as const,
  native_category: 'NOSQL_DATABASE' as const,
  native_capabilities: ['DATABASE', 'COLLECTION'],
  accepted_data_kinds: ['NOSQL' as const],
  adapter_available: true,
  config_schema_version: '1.0',
  icon_ref: 'connector:mongodb',
  documentation_summary: 'MongoDB connector.',
  allowed_actions: ['VIEW' as const, 'CREATE_SOURCE' as const, 'VALIDATE' as const, 'DISCOVER' as const],
  disabled_reason: null,
};

function renderPage() {
  const queryClient = new QueryClient({defaultOptions: {queries: {retry: false}}});
  return render(
    <MemoryRouter>
      <QueryClientProvider client={queryClient}>
        <SourceCreatePage />
      </QueryClientProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  getConnectors.mockResolvedValue({items: [connector], next_cursor: null});
  createSource.mockResolvedValue({
    source_id: 'source-1', source_key: 'atlas-sales', display_name: 'Atlas Sales',
    connector_key: 'mongodb', lifecycle: 'ACTIVE', validation_state: 'NOT_RUN',
    discovery_state: 'NOT_RUN', technical_owner_id: 'data-team', updated_at: '2026-10-22T00:00:00Z',
    allowed_actions: ['VALIDATE'],
  });
});

it('preserves every field across back/next navigation and submits the complete payload', async () => {
  renderPage();

  await screen.findByText('MongoDB · MongoDB Inc.');
  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));

  fireEvent.change(await screen.findByLabelText('Mã nguồn'), {target: {value: 'atlas-sales'}});
  fireEvent.change(screen.getByLabelText('Tên hiển thị'), {target: {value: 'Atlas Sales'}});
  fireEvent.change(screen.getByLabelText('Technical owner'), {target: {value: 'data-team'}});
  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));

  fireEvent.change(await screen.findByLabelText('Atlas username'), {target: {value: 'atlas_reader'}});
  fireEvent.change(screen.getByLabelText('Atlas password'), {target: {value: 'Secret-123!'}});
  expect(screen.getByLabelText('Authentication database')).toHaveValue('admin');

  fireEvent.click(screen.getByRole('button', {name: 'Quay lại'}));
  expect(await screen.findByLabelText('Mã nguồn')).toHaveValue('atlas-sales');
  expect(screen.getByLabelText('Tên hiển thị')).toHaveValue('Atlas Sales');
  expect(screen.getByLabelText('Technical owner')).toHaveValue('data-team');
  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));
  expect(await screen.findByLabelText('Atlas username')).toHaveValue('atlas_reader');
  expect(screen.getByLabelText('Atlas password')).toHaveValue('Secret-123!');
  expect(screen.getByLabelText('Authentication database')).toHaveValue('admin');

  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));
  fireEvent.change(await screen.findByLabelText('Atlas SRV host'), {target: {value: 'cluster0.example.mongodb.net'}});
  fireEvent.change(screen.getByLabelText('Database'), {target: {value: 'sales'}});
  fireEvent.change(screen.getByLabelText('Chỉ include collections'), {target: {value: 'orders,customers'}});
  fireEvent.change(screen.getByLabelText('Loại trừ collections'), {target: {value: 'audit_*'}});

  fireEvent.click(screen.getByRole('button', {name: 'Quay lại'}));
  expect(await screen.findByLabelText('Atlas username')).toHaveValue('atlas_reader');
  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));
  expect(await screen.findByLabelText('Atlas SRV host')).toHaveValue('cluster0.example.mongodb.net');
  expect(screen.getByLabelText('Database')).toHaveValue('sales');
  expect(screen.getByLabelText('Chỉ include collections')).toHaveValue('orders,customers');
  expect(screen.getByLabelText('Loại trừ collections')).toHaveValue('audit_*');

  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));
  await screen.findByText('Review cấu hình đã che thông tin nhạy cảm');
  expect(screen.getByText(/Atlas Sales/)).toBeInTheDocument();
  expect(screen.getByText('cluster0.example.mongodb.net')).toBeInTheDocument();
  expect(screen.getByText('orders,customers')).toBeInTheDocument();
  expect(screen.queryByText('Secret-123!')).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', {name: 'Tạo nguồn'}));
  await waitFor(() => expect(createSource).toHaveBeenCalledTimes(1));
  expect(createSource).toHaveBeenCalledWith({
    connector_key: 'mongodb',
    source_key: 'atlas-sales',
    display_name: 'Atlas Sales',
    credential: {username: 'atlas_reader', password: 'Secret-123!', auth_source: 'admin'},
    technical_owner_id: 'data-team',
    endpoint: {srv_host: 'cluster0.example.mongodb.net', database: 'sales', tls_mode: 'REQUIRED'},
    scope: {database: 'sales', include_collections: ['orders', 'customers'], exclude_collections: ['audit_*']},
  });
});
