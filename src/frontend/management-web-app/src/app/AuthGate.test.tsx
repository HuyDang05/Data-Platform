import {cleanup, render, screen} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {resetSession, setSession} from '../shared/api/session';
import {AuthGate} from './AuthGate';
import {createQueryClient, Providers} from './providers';
import {AppShell} from './shell/AppShell';

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});
}

const REVIEWER = {
  username: 'reviewer', display_name: 'Quality Reviewer', role: 'REVIEWER', organization_id: 'thesis-org',
  is_admin: false, revision: 3, features: ['screen.quality', 'screen.review', 'action.m08ReviewDecision'],
};
const ADMIN = {...REVIEWER, username: 'admin', display_name: 'Platform Administrator', role: 'PLATFORM_ADMIN', is_admin: true, features: []};

function backend(me: () => Response, signInRequired = true) {
  return vi.fn(async (input: RequestInfo | URL) => {
    const path = String(input).split('?')[0] ?? '';
    if (path === '/api/management/v1/auth/config') return json({mode: signInRequired ? 'accounts' : 'development_headers', sign_in_required: signInRequired});
    if (path === '/api/management/v1/auth/me') return me();
    return json({code: 'NOT_MOCKED'}, 404);
  });
}

function renderApp(path: string) {
  const router = createMemoryRouter([
    {path: '/login', element: <p>Sign-in form</p>},
    {element: <AuthGate />, children: [
      {path: '/', element: <AppShell />, children: [{index: true, element: <p>Overview page</p>}, {path: '*', element: <p>Screen content</p>}]},
    ]},
  ], {initialEntries: [path]});
  return render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

beforeEach(() => { localStorage.clear(); resetSession(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); resetSession(); });

describe('[FR-15] Sign-in gate and role-based locks', () => {
  it('sends a visitor without a session to the sign-in form', async () => {
    vi.stubGlobal('fetch', backend(() => json(REVIEWER)));
    renderApp('/quality');
    expect(await screen.findByText('Sign-in form')).toBeInTheDocument();
  });

  it('keeps the development identity when the gateway does not require sign-in', async () => {
    vi.stubGlobal('fetch', backend(() => json(REVIEWER), false));
    renderApp('/pipeline/stages');
    expect(await screen.findByText('Screen content')).toBeInTheDocument();
    expect(screen.queryByRole('link', {name: /Access Control/})).not.toBeInTheDocument();
  });

  it('locks the screens the administrator did not grant and hides Access Control', async () => {
    setSession({organizationId: 'thesis-org', principalId: 'reviewer', roles: ['REVIEWER'], accessToken: 'dps1.a.b'});
    vi.stubGlobal('fetch', backend(() => json(REVIEWER)));
    renderApp('/pipeline/stages');
    expect(await screen.findByRole('heading', {name: 'Stage Orchestration is locked'})).toBeInTheDocument();
    expect(screen.queryByText('Screen content')).not.toBeInTheDocument();
    expect(screen.getByRole('link', {name: 'Stage Orchestration (locked)'})).toHaveAttribute('aria-disabled', 'true');
    expect(screen.getByRole('link', {name: 'Review Workspace'})).toHaveAttribute('href', '/quality/review');
    expect(screen.queryByRole('link', {name: /Access Control/})).not.toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Account reviewer'})).toBeInTheDocument();
  });

  it('opens granted screens and their detail routes', async () => {
    setSession({organizationId: 'thesis-org', principalId: 'reviewer', roles: ['REVIEWER'], accessToken: 'dps1.a.b'});
    vi.stubGlobal('fetch', backend(() => json(REVIEWER)));
    renderApp('/quality/reports/r-1');
    expect(await screen.findByText('Screen content')).toBeInTheDocument();
  });

  it('gives the administrator every screen and the Access Control entry', async () => {
    setSession({organizationId: 'thesis-org', principalId: 'admin', roles: ['PLATFORM_ADMIN'], accessToken: 'dps1.a.b'});
    vi.stubGlobal('fetch', backend(() => json(ADMIN)));
    renderApp('/pipeline/stages');
    expect(await screen.findByText('Screen content')).toBeInTheDocument();
    expect(screen.getByRole('link', {name: 'Access Control'})).toHaveAttribute('href', '/administration/access-control');
    expect(screen.queryByRole('link', {name: /\(locked\)/})).not.toBeInTheDocument();
  });

  it('returns to the sign-in form when the session was revoked', async () => {
    setSession({organizationId: 'thesis-org', principalId: 'reviewer', roles: ['REVIEWER'], accessToken: 'dps1.a.b'});
    vi.stubGlobal('fetch', backend(() => json({code: 'AUTHENTICATION_REQUIRED', detail: 'sign in again', status: 401}, 401)));
    renderApp('/quality');
    expect(await screen.findByText('Sign-in form')).toBeInTheDocument();
  });
});
