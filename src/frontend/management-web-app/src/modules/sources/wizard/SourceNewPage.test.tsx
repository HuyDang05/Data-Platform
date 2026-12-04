import {cleanup, fireEvent, render, screen, waitFor} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {SourceNewPage} from './SourceNewPage';
import {buildRequest, EMPTY_FORM, maskEmail, parseServiceAccount, validateStep} from './wizard.model';

const base = {provider: 'P', native_capabilities: [], accepted_data_kinds: [], adapter_available: true, config_schema_version: '1.0', documentation_summary: '', disabled_reason: null};
const CONNECTORS = [
  {...base, key: 'mongodb', name_en: 'MongoDB', provider: 'MongoDB, Inc.', project_scope: 'THESIS_CORE', runtime_status: 'AVAILABLE', native_category: 'NOSQL_DATABASE', allowed_actions: ['VIEW', 'CREATE_SOURCE']},
  {...base, key: 'google-drive', name_en: 'Google Drive', provider: 'Google', project_scope: 'THESIS_CORE', runtime_status: 'AVAILABLE', native_category: 'COLLABORATIVE_FILE_STORAGE', allowed_actions: ['VIEW', 'CREATE_SOURCE']},
  {...base, key: 'apache-cassandra', name_en: 'Apache Cassandra', project_scope: 'CATALOG_ONLY', runtime_status: 'NOT_IMPLEMENTED', native_category: 'NOSQL_DATABASE', allowed_actions: ['VIEW']},
];
const SRC = '8c1d5e07a3f24b91b6d0c45e92a7f813';
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(post: (body: Record<string, unknown>) => Response, path = '/sources/new') {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input).split('?')[0] ?? '';
    if (init?.method === 'POST') return url.endsWith('/sources') ? post(JSON.parse(String(init.body)) as Record<string, unknown>) : json({run_id: 'r-1'}, 202);
    if (url.endsWith('/connectors')) return json({items: CONNECTORS});
    if (url.endsWith('/sources')) return json({items: [{source_id: 'x', source_key: 'qh-commerce-mongo', display_name: 'a', connector_key: 'mongodb', lifecycle: 'ACTIVE', validation_state: 'NOT_RUN', discovery_state: 'NOT_RUN', updated_at: '2026-11-25T00:00:00Z'}]});
    return json({code: 'NOT_MOCKED'}, 404);
  });
  vi.stubGlobal('fetch', fetchMock);
  const router = createMemoryRouter([{path: '/sources/new', element: <SourceNewPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: [path]});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return fetchMock;
}
const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), {target: {value}});
const next = () => fireEvent.click(screen.getByRole('button', {name: 'Continue'}));

async function fillMongo() {
  fireEvent.click(await screen.findByRole('radio', {name: /MongoDB/}));
  next();
  type('Source key (source_key)', 'qh-commerce-mongo-2'); type('Display name', 'Quang Huy Commerce'); type('Technical owner', 'khoa'); type('Business owner', 'ha');
  next();
  type('Atlas SRV host', 'cluster0.qh7x2.mongodb.net'); type('Database', 'qh_commerce'); type('Username', 'op_reader'); type('Password', 'S3cret-pass');
  next();
  next();
}

beforeEach(() => { localStorage.clear(); resetSession(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15][TC-UI-002][FR-01][FR-11] Source wizard', () => {
  it('lists only CREATE_SOURCE connectors as selectable and the rest as disabled catalog tiles', async () => {
    renderPage(() => json({}));
    expect(await screen.findByRole('radio', {name: /Google Drive/})).toBeInTheDocument();
    expect(screen.queryByRole('radio', {name: /Cassandra/})).toBeNull();
    expect(screen.getByText('Apache Cassandra').closest('[aria-disabled="true"]')).not.toBeNull();
    expect(screen.getByRole('button', {name: 'Continue'})).toBeDisabled();
  });

  it('blocks a taken source_key and a missing owner, then registers and shows the receipt', async () => {
    let posted: Record<string, unknown> = {};
    renderPage(body => {
      posted = body;
      return json({source_id: SRC, source_key: 'qh-commerce-mongo-2', lifecycle: 'DRAFT', credential_receipt: {reference_id: '9a3e1d70c2b84f56b8e0d41a7c6f2e93', credential_type: 'MONGODB_ATLAS_SRV_PASSWORD', masked_identifier: 'op***@cluster0', created_at: '2026-11-25T03:34:12Z'}}, 201);
    });
    fireEvent.click(await screen.findByRole('radio', {name: /MongoDB/}));
    next();
    type('Source key (source_key)', 'qh-commerce-mongo'); type('Display name', 'X'); type('Technical owner', 'khoa'); type('Business owner', 'ha');
    await waitFor(() => expect(screen.getByText('Already exists')).toBeInTheDocument());
    next();
    expect(screen.getByText(/already exists\. Choose another key/)).toBeInTheDocument();
    type('Source key (source_key)', 'qh-commerce-mongo-2');
    type('Business owner', '');
    expect(screen.getByText('A missing business owner blocks publishing.')).toBeInTheDocument();
    type('Business owner', 'ha');
    next();
    type('Atlas SRV host', 'cluster0.qh7x2.mongodb.net'); type('Database', 'qh_commerce'); type('Username', 'op_reader'); type('Password', 'S3cret-pass');
    next(); next();
    expect(screen.getAllByText('•••••• will be stored in the vault').length).toBeGreaterThan(0);
    expect(screen.queryByText('S3cret-pass')).toBeNull();
    fireEvent.click(screen.getByRole('button', {name: 'Create source'}));
    expect(await screen.findByText('Source created')).toBeInTheDocument();
    expect(screen.getByText('op***@cluster0')).toBeInTheDocument();
    expect(screen.getByRole('link', {name: 'Open source details'})).toHaveAttribute('href', `/sources/${SRC}`);
    expect(posted).toMatchObject({connector_key: 'mongodb', source_key: 'qh-commerce-mongo-2', business_owner_id: 'ha', credential: {username: 'op_reader', password: 'S3cret-pass', auth_source: 'admin'}, endpoint: {srv_host: 'cluster0.qh7x2.mongodb.net', tls_mode: 'REQUIRED'}});
  });

  it('maps a backend error to its step and offers the way back', async () => {
    renderPage(() => json({code: 'MANAGEMENT_CREDENTIAL_INVALID', detail: 'bad'}, 422));
    await fillMongo();
    fireEvent.click(screen.getByRole('button', {name: 'Create source'}));
    expect(await screen.findByText('Invalid credentials')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Back to step 3 · Authentication'}));
    expect(screen.getByRole('heading', {name: 'Authentication'})).toBeInTheDocument();
    expect(screen.getByLabelText('Username')).toHaveValue('op_reader');
  });

  it('pre-selects the connector requested by the catalog', async () => {
    renderPage(() => json({}), '/sources/new?connector=google-drive');
    expect(await screen.findByRole('radio', {name: /Google Drive/, checked: true})).toBeInTheDocument();
  });
});

describe('wizard model', () => {
  it('validates keys, scope and builds the gateway contract', () => {
    expect(validateStep(1, {...EMPTY_FORM, key: 'Ab'}, 'mongodb', new Set()).key).toMatch(/Lowercase letters/);
    expect(validateStep(2, {...EMPTY_FORM, host: 'mongodb+srv://x'}, 'mongodb', new Set()).host).toMatch(/Hostname/);
    expect(validateStep(3, {...EMPTY_FORM, root: [], depth: '99'}, 'google-drive', new Set())).toMatchObject({root: expect.any(String), depth: expect.any(String)});
    const sa = parseServiceAccount('a.json', JSON.stringify({type: 'service_account', client_email: 'svc-x@p.iam.gserviceaccount.com', private_key: 'k', token_uri: 'u'}));
    expect(sa.ok && maskEmail(sa.value.email)).toBe('svc***@p.iam.gserviceaccount.com');
    expect(parseServiceAccount('a.json', '{}').ok).toBe(false);
    if (sa.ok) expect(buildRequest({...EMPTY_FORM, key: 'k-1x', name: 'n', tech: 't', biz: 'b', root: ['f1'], sa: sa.value}, 'google-drive')).toMatchObject({connector_key: 'google-drive', scope: {root_folder_ids: ['f1'], max_depth: 20, include_shared_drives: false}});
  });
});
