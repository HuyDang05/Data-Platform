import {afterEach, describe, expect, it, vi} from 'vitest';
import {getConnector, getConnectors, getDashboard, ManagementApiError} from './management';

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
});
