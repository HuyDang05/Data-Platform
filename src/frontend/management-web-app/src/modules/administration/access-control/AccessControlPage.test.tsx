import {cleanup, render, screen, waitFor, within} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {useEffect, type ReactNode} from 'react';
import {MemoryRouter} from 'react-router-dom';
import {afterEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import type {AccessProfile} from '../../../shared/api/access';
import {useSession} from '../../../shared/api/SessionProvider';
import {AccessControlPage} from './AccessControlPage';
import {changeCount, defaultMatrix, setRow, toggle} from './access-control.model';

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});
}

const CATALOG = [
  {key: 'screen.stages', kind: 'screen', group: 'Processing', label: 'Stage Orchestration', description: 'Start stages', default_roles: ['OPERATOR']},
  {key: 'action.runControl', kind: 'action', group: 'Processing', label: 'Control processing runs', description: 'Retry runs', default_roles: ['OPERATOR']},
];
const ROLES = ['OPERATOR', 'DATA_STEWARD', 'APPROVER', 'REVIEWER', 'AUDITOR'];

function state(revision: number, reviewer: string[] = []) {
  return {
    revision, updated_at: '2026-12-03T01:00:00Z', updated_by: 'admin', catalog: CATALOG,
    roles: [
      {role: 'PLATFORM_ADMIN', editable: false, features: CATALOG.map(item => item.key)},
      ...ROLES.map(role => ({role, editable: true, features: role === 'OPERATOR' ? ['action.runControl', 'screen.stages'] : role === 'REVIEWER' ? reviewer : []})),
    ],
    accounts: [
      {username: 'admin', display_name: 'Platform Administrator', role: 'PLATFORM_ADMIN', organization_id: 'thesis-org', enabled: true, updated_at: '2026-12-03T01:00:00Z'},
      {username: 'reviewer', display_name: 'Quality Reviewer', role: 'REVIEWER', organization_id: 'thesis-org', enabled: true, updated_at: '2026-12-03T01:00:00Z'},
    ],
  };
}

const ADMIN: AccessProfile = {username: 'admin', display_name: 'Platform Administrator', role: 'PLATFORM_ADMIN', organization_id: 'thesis-org', is_admin: true, features: [], revision: 4};

function AsAdmin({children, profile = ADMIN}: {children: ReactNode; profile?: AccessProfile}) {
  const {setAccess, access} = useSession();
  useEffect(() => { setAccess(profile); }, [profile, setAccess]);
  return access ? <>{children}</> : null;
}

function renderPage(profile?: AccessProfile) {
  render(<Providers client={createQueryClient()}><MemoryRouter><AsAdmin profile={profile}><AccessControlPage /></AsAdmin></MemoryRouter></Providers>);
}

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Access control model', () => {
  it('toggles cells and rows and counts changes', () => {
    const base = {OPERATOR: ['a'], REVIEWER: []};
    const next = toggle(base, 'REVIEWER', 'a');
    expect(next.REVIEWER).toEqual(['a']);
    expect(changeCount(base, next)).toBe(1);
    expect(setRow(next, ['OPERATOR', 'REVIEWER'], 'a', false)).toEqual({OPERATOR: [], REVIEWER: []});
    expect(defaultMatrix(state(1) as never).OPERATOR).toEqual(['action.runControl', 'screen.stages']);
  });
});

describe('[FR-15] Access Control page', () => {
  it('saves only the changed roles with the loaded revision', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input).split('?')[0] ?? '';
      if (path === '/api/management/v1/access-control' && (init?.method ?? 'GET') === 'GET') return json(state(4));
      if (path === '/api/management/v1/access-control/role-features') return json(state(5, ['action.runControl']));
      return json({code: 'NOT_MOCKED'}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    renderPage();
    const user = userEvent.setup();
    const cell = await screen.findByRole('checkbox', {name: 'Control processing runs for Reviewer'});
    expect(cell).not.toBeChecked();
    await user.click(cell);
    await user.click(screen.getByRole('button', {name: 'Save 1 change'}));
    await waitFor(() => expect(fetchMock.mock.calls.some(([input]) => String(input).endsWith('/role-features'))).toBe(true));
    const call = fetchMock.mock.calls.find(([input]) => String(input).endsWith('/role-features'));
    expect(call?.[1]?.method).toBe('PUT');
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({role_features: {REVIEWER: ['action.runControl']}, expected_revision: 4});
    expect(await screen.findByText(/Revision 5/)).toBeInTheDocument();
    expect(screen.getByRole('checkbox', {name: 'Control processing runs for Reviewer'})).toBeChecked();
  });

  it('protects the administrator’s own account and resets passwords', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input).split('?')[0] ?? '';
      if (path === '/api/management/v1/access-control') return json(state(4));
      if (path === '/api/management/v1/access-control/accounts/reviewer/password') return json(state(5));
      return json({code: 'NOT_MOCKED'}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);
    renderPage();
    const user = userEvent.setup();
    await user.click(await screen.findByRole('tab', {name: /Accounts/}));
    expect(screen.getByRole('combobox', {name: 'Role of admin'})).toBeDisabled();
    expect(screen.getByRole('switch', {name: 'Disable admin'})).toBeDisabled();
    expect(screen.getByRole('switch', {name: 'Disable reviewer'})).toBeEnabled();
    const row = screen.getByText('Quality Reviewer').closest('tr');
    await user.click(within(row as HTMLElement).getByRole('button', {name: 'Reset password'}));
    const dialog = screen.getByRole('dialog');
    const input = within(dialog).getByLabelText('New password');
    await user.clear(input);
    await user.type(input, 'Fresh-pass-77');
    await user.click(within(dialog).getByRole('button', {name: 'Set password'}));
    expect(await within(dialog).findByText('Fresh-pass-77')).toBeInTheDocument();
  });

  it('is unavailable to other roles', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => json({}, 404)));
    renderPage({...ADMIN, username: 'reviewer', role: 'REVIEWER', is_admin: false});
    expect(await screen.findByText('Only the platform administrator manages access')).toBeInTheDocument();
  });
});
