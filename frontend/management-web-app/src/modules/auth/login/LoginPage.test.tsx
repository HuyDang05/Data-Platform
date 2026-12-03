import {cleanup, render, screen, waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {getSession, resetSession} from '../../../shared/api/session';
import {LoginPage} from './LoginPage';

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});
}

const ACCOUNT = {
  username: 'operator', display_name: 'Platform Operator', role: 'OPERATOR', organization_id: 'thesis-org',
  is_admin: false, revision: 1, features: ['screen.runs', 'action.runControl'],
};

function backend(login: (body: {username: string; password: string}) => Response) {
  return vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input).split('?')[0] ?? '';
    if (path === '/api/management/v1/auth/config') return json({mode: 'accounts', sign_in_required: true});
    if (path === '/api/management/v1/auth/login') return login(JSON.parse(String(init?.body)) as {username: string; password: string});
    return json({code: 'NOT_MOCKED'}, 404);
  });
}

function renderLogin(path = '/login?next=%2Fpipeline%2Fruns') {
  const router = createMemoryRouter([
    {path: '/login', element: <LoginPage />},
    {path: '*', element: <p>Signed-in area</p>},
  ], {initialEntries: [path]});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return router;
}

beforeEach(() => { localStorage.clear(); resetSession(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); resetSession(); });

describe('[FR-15] Sign-in page', () => {
  it('signs in, stores the session and returns to the requested screen', async () => {
    const fetchMock = backend(() => json({access_token: 'dps1.token.sig', token_type: 'Bearer', expires_at: '2026-12-03T20:00:00Z', account: ACCOUNT}));
    vi.stubGlobal('fetch', fetchMock);
    const router = renderLogin();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Username'), 'operator');
    await user.type(screen.getByLabelText('Password'), 'Secret-pass-1');
    await user.click(screen.getByRole('button', {name: 'Sign in'}));
    expect(await screen.findByText('Signed-in area')).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/pipeline/runs');
    expect(getSession()).toMatchObject({principalId: 'operator', roles: ['OPERATOR'], accessToken: 'dps1.token.sig', organizationId: 'thesis-org'});
    const loginCall = fetchMock.mock.calls.find(([input]) => String(input).endsWith('/auth/login'));
    expect(new Headers(loginCall?.[1]?.headers).get('X-Roles')).toBeNull();
  });

  it('shows a generic message for wrong credentials and offers no registration', async () => {
    vi.stubGlobal('fetch', backend(() => json({code: 'INVALID_CREDENTIALS', detail: 'username or password is incorrect', status: 401}, 401)));
    renderLogin('/login');
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Username'), 'operator');
    await user.type(screen.getByLabelText('Password'), 'wrong');
    await user.click(screen.getByRole('button', {name: 'Sign in'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('Incorrect username or password.');
    expect(screen.getByLabelText('Password')).toHaveValue('');
    expect(screen.queryByText(/sign up|register|create account/i)).not.toBeInTheDocument();
    expect(getSession().accessToken).toBeUndefined();
  });

  it('never redirects outside the console after sign-in', async () => {
    vi.stubGlobal('fetch', backend(() => json({access_token: 't', token_type: 'Bearer', expires_at: '2026-12-03T20:00:00Z', account: ACCOUNT})));
    const router = renderLogin('/login?next=%2F%2Fevil.example');
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Username'), 'operator');
    await user.type(screen.getByLabelText('Password'), 'Secret-pass-1');
    await user.click(screen.getByRole('button', {name: 'Sign in'}));
    await waitFor(() => expect(router.state.location.pathname).toBe('/'));
  });
});
