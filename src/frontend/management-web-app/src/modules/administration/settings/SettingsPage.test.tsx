import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {shortcutAction} from '../../../app/shell/shortcuts';
import {DEFAULT_PREFERENCES, getPreferences, setPreferences} from '../../../shared/preferences/preferences';
import {POLL} from '../../../shared/api/polling';
import {getSession, resetSession} from '../../../shared/api';
import {SettingsPage} from './SettingsPage';

const HEALTH = {
  schema_version: '1.0', producer: 'data-platform-api', status: 'healthy',
  application: {name: 'data-platform', version: '0.1.0', source_revision: 'a'.repeat(40), built_at: '2026-11-25T00:00:00Z', supported_migration_heads: ['l2w5_0001', 'l3m04_0002']},
  observed_at: '2026-11-25T03:32:05Z', correlation_id: 'c9b2e41f07a34c58b1d6e0a93f7c2d84',
  checks: {operational_database: {status: 'up', duration_ms: 42}, migration: {status: 'compatible', duration_ms: 18}, broker: {status: 'up', duration_ms: 9}},
  scope: {worker_execution_checked: false},
};

function renderPage() {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(HEALTH), {status: 200, headers: {'Content-Type': 'application/json'}})));
  const router = createMemoryRouter([{path: '/', element: <SettingsPage />}], {initialEntries: ['/']});
  return render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

beforeEach(() => { localStorage.clear(); setPreferences(DEFAULT_PREFERENCES); resetSession(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Settings', () => {
  it('shows real health info and applies the permission table to the draft roles', async () => {
    renderPage();
    expect(await screen.findByText('l2w5_0001, l3m04_0002')).toBeInTheDocument();
    expect(screen.getByText('data-platform')).toBeInTheDocument();
    const table = screen.getByRole('table', {name: 'Roles required per command'});
    expect(within(table).getAllByText('Allowed')).toHaveLength(4);
    fireEvent.click(screen.getByLabelText('Platform administration'));
    expect(screen.getByText('Unsaved changes')).toBeInTheDocument();
    expect(within(table).getAllByText('Missing role')).toHaveLength(4);
    fireEvent.click(screen.getByLabelText('Auditor'));
    expect(within(table).getAllByText('Allowed')).toHaveLength(1);
  });

  it('saves density, polling and session only on save, and reverts otherwise', async () => {
    renderPage();
    fireEvent.click(screen.getByRole('radio', {name: 'Comfortable (44px)'}));
    fireEvent.change(screen.getByLabelText('Static pages'), {target: {value: '60'}});
    fireEvent.change(screen.getByLabelText('User'), {target: {value: 'reviewer-1'}});
    expect(getPreferences().staticSeconds).toBe(30);
    fireEvent.click(screen.getByRole('button', {name: 'Undo'}));
    expect(screen.queryByText('Unsaved changes')).not.toBeInTheDocument();
    expect(screen.getByLabelText('User')).toHaveValue('operator');

    fireEvent.click(screen.getByRole('radio', {name: 'Comfortable (44px)'}));
    fireEvent.change(screen.getByLabelText('Static pages'), {target: {value: '60'}});
    fireEvent.change(screen.getByLabelText('User'), {target: {value: 'reviewer-1'}});
    fireEvent.click(screen.getByRole('button', {name: 'Save settings'}));
    expect(await screen.findByText('Settings saved')).toBeInTheDocument();
    expect(getPreferences()).toMatchObject({density: 'comfortable', staticSeconds: 60});
    expect(POLL.static).toBe(60_000);
    expect(getSession().principalId).toBe('reviewer-1');
  });

  it('blocks saving without a role', () => {
    renderPage();
    fireEvent.click(screen.getByLabelText('Platform administration'));
    expect(screen.getByText('Select at least one role.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Save settings'}));
    expect(getSession().roles).toEqual(['PLATFORM_ADMIN']);
  });
});

describe('shortcuts', () => {
  const key = (k: string, extra: object = {}) => ({key: k, metaKey: false, ctrlKey: false, altKey: false, target: document.body, ...extra});
  it('maps chords and the G sequence, ignoring typing', () => {
    expect(shortcutAction(key('k', {ctrlKey: true}), false)).toEqual({kind: 'palette'});
    expect(shortcutAction(key('g'), false)).toEqual({kind: 'arm-g'});
    // Autofill keydown events carry no key: ignored instead of throwing.
    expect(shortcutAction({...key('a'), key: undefined as unknown as string}, false)).toBeNull();
    expect(shortcutAction(key('p'), true)).toEqual({kind: 'navigate', to: '/pipeline'});
    expect(shortcutAction(key('r'), true)).toEqual({kind: 'navigate', to: '/quality/review'});
    expect(shortcutAction(key('p'), false)).toBeNull();
    expect(shortcutAction(key('/', {target: document.createElement('input')}), false)).toBeNull();
  });
});
