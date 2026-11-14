import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {cleanup, fireEvent, render, screen, waitFor} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {afterEach, beforeEach, expect, it, vi} from 'vitest';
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

const driveConnector = {
  ...connector,
  key: 'google-drive',
  name_en: 'Google Drive',
  provider: 'Google',
  native_category: 'DOCUMENT_STORAGE',
};

function renderPage(initialEntry = '/sources/new') {
  const queryClient = new QueryClient({defaultOptions: {queries: {retry: false}}});
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <QueryClientProvider client={queryClient}>
        <SourceCreatePage />
      </QueryClientProvider>
    </MemoryRouter>,
  );
}

it('preselects the connector requested by the connector-detail deep link', async () => {
  getConnectors.mockResolvedValue({items: [connector, driveConnector], next_cursor: null});

  renderPage('/sources/new?connector=google-drive');

  expect(await screen.findByText('Google Drive · Google')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));
  expect(await screen.findByPlaceholderText('drive-finance')).toBeInTheDocument();
});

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

afterEach(cleanup);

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
  expect(screen.getByLabelText('Business owner')).toHaveValue('operator');
  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));
  expect(await screen.findByLabelText('Atlas username')).toHaveValue('atlas_reader');
  expect(screen.getByLabelText('Atlas password')).toHaveValue('Secret-123!');
  expect(screen.getByLabelText('Authentication database')).toHaveValue('admin');

  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));
  fireEvent.change(await screen.findByLabelText('Atlas SRV host'), {target: {value: 'cluster0.example.mongodb.net'}});
  fireEvent.change(screen.getByLabelText('Database'), {target: {value: 'sales'}});
  fireEvent.change(screen.getByLabelText('Chỉ include collections'), {target: {value: 'orders,customers'}});
  fireEvent.change(screen.getByLabelText('Loại trừ collections'), {target: {value: 'audit_*'}});
  expect(screen.getByText('Tự động phát hiện (khuyến nghị)')).toBeInTheDocument();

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
    business_owner_id: 'operator',
    endpoint: {srv_host: 'cluster0.example.mongodb.net', database: 'sales', tls_mode: 'REQUIRED'},
    scope: {database: 'sales', include_collections: ['orders', 'customers'], exclude_collections: ['audit_*'], id_bson_type: 'auto'},
  });
}, 30_000);

it('creates a draft Google Drive source without starting a run or exposing the private key', async () => {
  getConnectors.mockResolvedValue({items: [connector, driveConnector], next_cursor: null});
  createSource.mockResolvedValue({
    source_id: 'source-drive', source_key: 'drive-finance', display_name: 'Drive Finance',
    connector_key: 'google-drive', lifecycle: 'DRAFT', validation_state: 'NOT_RUN',
    discovery_state: 'NOT_RUN', technical_owner_id: 'data-team', updated_at: '2026-10-23T00:00:00Z',
    credential_ref: 'cred-safe-reference', allowed_actions: ['VALIDATE'],
  });
  renderPage();

  await screen.findByText('MongoDB · MongoDB Inc.');
  fireEvent.mouseDown(screen.getByLabelText('Connector'));
  fireEvent.click(await screen.findByText('Google Drive · Google'));
  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));
  fireEvent.change(await screen.findByLabelText('Mã nguồn'), {target: {value: 'drive-finance'}});
  fireEvent.change(screen.getByLabelText('Tên hiển thị'), {target: {value: 'Drive Finance'}});
  fireEvent.change(screen.getByLabelText('Technical owner'), {target: {value: 'data-team'}});
  fireEvent.change(screen.getByLabelText('Business owner'), {target: {value: 'finance-owner'}});
  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));

  const privateKey = '-----BEGIN PRIVATE KEY-----\\nPRIVATE-TEST\\n-----END PRIVATE KEY-----\\n';
  const serviceAccount = JSON.stringify({
    type: 'service_account', client_email: 'drive-reader@example.test', private_key: privateKey,
    token_uri: 'https://oauth2.googleapis.com/token',
  });
  fireEvent.change(await screen.findByLabelText('Service Account JSON'), {target: {value: serviceAccount}});
  expect(screen.getByText(/client_email: drive-reader@example.test/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));

  fireEvent.change(await screen.findByLabelText('Root folder IDs'), {target: {value: 'root-a, root-b'}});
  fireEvent.change(screen.getByLabelText('Shared Drive ID'), {target: {value: 'shared-1'}});
  fireEvent.change(screen.getByLabelText('MIME types'), {target: {value: 'application/pdf, text/csv'}});
  fireEvent.click(screen.getByRole('button', {name: 'Tiếp tục'}));

  await screen.findByText('Review cấu hình đã che thông tin nhạy cảm');
  expect(screen.getByText('dri•••@example.test')).toBeInTheDocument();
  expect(screen.queryByText(/PRIVATE-TEST/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', {name: 'Tạo nguồn'}));

  await waitFor(() => expect(createSource).toHaveBeenCalledTimes(1));
  expect(createSource).toHaveBeenCalledWith({
    connector_key: 'google-drive', source_key: 'drive-finance', display_name: 'Drive Finance',
    credential: {service_account_json: serviceAccount}, technical_owner_id: 'data-team', business_owner_id: 'finance-owner',
    endpoint: {shared_drive_id: 'shared-1'},
    scope: {
      root_folder_ids: ['root-a', 'root-b'], recursive: true,
      include_mime_types: ['application/pdf', 'text/csv'], include_shared_drives: true,
      include_shortcuts: false, max_depth: 20,
    },
  });
  expect(await screen.findByText(/Receipt: source-drive · DRAFT · validation\/discovery NOT_RUN/)).toBeInTheDocument();
  expect(screen.queryByText(/PRIVATE-TEST/)).not.toBeInTheDocument();
}, 30_000);
