import {afterEach, describe, expect, it, vi} from 'vitest';
import {z} from 'zod';
import {getAudit, getHealth} from './controlPlane';
import {ApiError, classify} from './errors';
import {apiRequest, buildUrl} from './http';
import {pollWhileActive, POLL} from './polling';
import {DEFAULT_SESSION, getSession, hasAnyRole, identityHeaders, resetSession, setSession} from './session';

function respond(status: number, body: unknown, headers: Record<string, string> = {}) {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  return vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json', ...headers}}));
}

afterEach(() => {
  vi.unstubAllGlobals();
  resetSession();
});

describe('[TC-UI-001][FR-15] apiRequest', () => {
  it('sends session identity, a correlation id and an idempotency key', async () => {
    const fetchMock = respond(202, {ok: true}, {'X-Correlation-ID': 'server-corr'});
    vi.stubGlobal('fetch', fetchMock);
    setSession({organizationId: 'org-a', principalId: 'alice', roles: ['OPERATOR', 'AUDITOR']});

    const result = await apiRequest('/api/management/v1/x', {method: 'POST', body: {a: 1}, schema: z.object({ok: z.boolean()}), idempotent: true});

    expect(result).toEqual({data: {ok: true}, status: 202, correlationId: 'server-corr'});
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    const headers = new Headers(init.headers);
    expect(headers.get('X-Organization-ID')).toBe('org-a');
    expect(headers.get('X-Principal-ID')).toBe('alice');
    expect(headers.get('X-Roles')).toBe('OPERATOR,AUDITOR');
    expect(headers.get('X-Correlation-ID')).toBeTruthy();
    expect(headers.get('Idempotency-Key')).toBeTruthy();
    expect(init.body).toBe('{"a":1}');
  });

  it('maps gateway problem details to a not-configured error for the card', async () => {
    vi.stubGlobal('fetch', respond(503, {code: 'LAYER2_RUNTIME_UNAVAILABLE', detail: 'Layer 2 runtime is not enabled', correlation_id: 'c-1'}));
    const error = await apiRequest('/x', {schema: z.unknown()}).catch((value: unknown) => value);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({kind: 'not-configured', code: 'LAYER2_RUNTIME_UNAVAILABLE', correlationId: 'c-1', status: 503});
  });

  it('maps the Layer 4 envelope and FastAPI validation errors', async () => {
    vi.stubGlobal('fetch', respond(403, {code: 'L4_ACCESS_DENIED', message: 'Access denied', retryable: false, correlation_id: 'c-2'}));
    await expect(apiRequest('/x', {schema: z.unknown()})).rejects.toMatchObject({kind: 'forbidden', message: 'Access denied'});
    vi.stubGlobal('fetch', respond(422, {detail: [{loc: ['query', 'layer'], msg: 'String should match pattern'}]}));
    await expect(apiRequest('/x', {schema: z.unknown()})).rejects.toMatchObject({kind: 'invalid', message: 'query.layer: String should match pattern'});
  });

  it('reports contract drift and network failures explicitly', async () => {
    vi.stubGlobal('fetch', respond(200, {unexpected: true}));
    await expect(apiRequest('/x', {schema: z.object({items: z.array(z.string())})})).rejects.toMatchObject({kind: 'contract'});
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('offline'); }));
    await expect(apiRequest('/x', {schema: z.unknown()})).rejects.toMatchObject({kind: 'network', code: 'NETWORK_UNREACHABLE'});
  });

  it('accepts a 503 health observation and skips identity headers', async () => {
    const fetchMock = respond(503, {
      schema_version: '1.0', producer: 'data-platform-api', status: 'degraded',
      application: {application_name: 'data-platform', application_version: '0.1.0', source_revision: 'a'.repeat(40), built_at: '2026-11-24T00:00:00Z', supported_migration_heads: ['f000_0001']},
      observed_at: '2026-11-24T00:00:00Z', correlation_id: 'c',
      checks: {operational_database: {status: 'up', duration_ms: 4}, migration: {status: 'compatible', duration_ms: 3}, broker: {status: 'down', duration_ms: 5000, error_code: 'BROKER_UNAVAILABLE'}},
      scope: {worker_execution_checked: false},
    });
    vi.stubGlobal('fetch', fetchMock);
    const health = await getHealth();
    expect(health.status).toBe('degraded');
    expect(new Headers((fetchMock.mock.calls[0]?.[1] as RequestInit).headers).get('X-Roles')).toBeNull();
  });

  it('serializes audit filters into the query string', async () => {
    const fetchMock = respond(200, {items: [], next_cursor: null, sources: {L1: 'CONNECTED'}});
    vi.stubGlobal('fetch', fetchMock);
    await getAudit({layer: ['L1', 'L4'], correlation_id: 'abc', page_size: 50});
    expect(fetchMock.mock.calls[0]?.[0]).toBe('/api/management/v1/audit?correlation_id=abc&layer=L1%2CL4&page_size=50');
  });
});

describe('session and helpers', () => {
  it('normalizes the stored identity and checks roles', () => {
    setSession({organizationId: ' org ', principalId: '', roles: ['REVIEWER', 'REVIEWER', ' ']});
    expect(getSession()).toEqual({organizationId: 'org', principalId: DEFAULT_SESSION.principalId, roles: ['REVIEWER']});
    expect(hasAnyRole(getSession(), ['REVIEWER'])).toBe(true);
    expect(hasAnyRole(getSession(), ['OPERATOR'])).toBe(false);
    expect(identityHeaders(['DATA_STEWARD'])['X-Roles']).toBe('DATA_STEWARD');
  });

  it('sends the access token as a bearer credential only when one is set', () => {
    setSession({organizationId: 'org', principalId: 'p', roles: ['OPERATOR'], accessToken: ' secret '});
    expect(getSession().accessToken).toBe('secret');
    expect(identityHeaders().Authorization).toBe('Bearer secret');
    setSession({organizationId: 'org', principalId: 'p', roles: ['OPERATOR'], accessToken: '  '});
    expect(getSession().accessToken).toBeUndefined();
    expect(identityHeaders().Authorization).toBeUndefined();
  });

  it('classifies statuses and builds urls', () => {
    expect(classify(404, 'MANAGEMENT_NOT_FOUND')).toBe('not-found');
    expect(classify(409, 'M03-STALE-CANDIDATE')).toBe('conflict');
    expect(classify(504, 'L4_DEADLINE_EXCEEDED')).toBe('timeout');
    expect(buildUrl('/p', {a: undefined, b: '', c: 0, d: false})).toBe('/p?c=0&d=false');
  });

  it('stops polling on terminal states', () => {
    const interval = pollWhileActive<{state: string}>(data => data.state, POLL.running);
    expect(interval({state: {data: undefined}})).toBe(POLL.running);
    expect(interval({state: {data: {state: 'RUNNING'}}})).toBe(POLL.running);
    expect(interval({state: {data: {state: 'SUCCEEDED'}}})).toBe(false);
  });
});
