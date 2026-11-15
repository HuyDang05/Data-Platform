import {afterEach, describe, expect, it, vi} from 'vitest';
import {getConnector, getConnectors, getDashboard, ManagementApiError, processLayer2Manifest} from './management';

afterEach(() => vi.unstubAllGlobals());

function jsonResponse(body: unknown, status = 200, contentType = 'application/json') {
  return new Response(JSON.stringify(body), {status, headers: {'content-type': contentType}});
}

describe('management API', () => {
  it('uses same-origin read endpoints only', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({connector_count: 15, available_connector_count: 0, source_summary: {status: 'UNAVAILABLE'}, run_summary: {status: 'UNAVAILABLE'}, asset_summary: {status: 'UNAVAILABLE'}, approval_summary: {status: 'UNAVAILABLE'}, platform_health: {status: 'UNAVAILABLE'}, recent_activity: []}));
    vi.stubGlobal('fetch', fetchMock);
    await getDashboard();
    const request = fetchMock.mock.calls[0]?.[0] as Request;
    expect(request.method).toBe('GET');
    expect(request.url).toContain('/api/management/v1/dashboard');
  });

  it('validates catalog response rather than masking malformed data', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({items: [{key: 'broken'}]})));
    await expect(getConnectors()).rejects.toThrow();
  });

  it('normalizes Problem Details safely', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({title: 'Management request failed', detail: 'connector was not found', status: 404, code: 'MANAGEMENT_NOT_FOUND', correlation_id: '8774b255-7df3-4ad1-94d3-dc542293b5fb'}, 404, 'application/problem+json')));
    await expect(getConnector('missing')).rejects.toMatchObject({code: 'MANAGEMENT_NOT_FOUND', message: 'connector was not found'} satisfies Partial<ManagementApiError>);
  });

  it('preserves actor headers when a Layer 2 mutation adds an idempotency key', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({manifest_id: 'manifest-1', state: 'QUEUED'}, 202));
    vi.stubGlobal('fetch', fetchMock);

    await processLayer2Manifest('manifest-1');

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = new Headers(init.headers);
    expect(init.method).toBe('POST');
    expect(headers.get('X-Organization-ID')).toBe('thesis-org');
    expect(headers.get('X-Principal-ID')).toBe('operator');
    expect(headers.get('X-Roles')).toBe('PLATFORM_ADMIN');
    expect(headers.get('Idempotency-Key')).toBeTruthy();
  });

  it('surfaces FastAPI validation details instead of a generic 422 message', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({detail: [{loc: ['header', 'X-Organization-ID'], msg: 'Field required'}]}, 422)));

    await expect(processLayer2Manifest('manifest-1')).rejects.toMatchObject({
      status: 422,
      message: 'header.X-Organization-ID: Field required',
    } satisfies Partial<ManagementApiError>);
  });
});
