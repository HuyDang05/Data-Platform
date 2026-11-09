const tokenKey = 'data-platform.management.v2.token';

export function readManagementToken() {
  try { return globalThis.sessionStorage?.getItem(tokenKey) ?? ''; } catch { return ''; }
}

export function storeManagementToken(token: string) {
  const value = token.trim();
  if (!value) throw new Error('Bearer token không được để trống.');
  globalThis.sessionStorage?.setItem(tokenKey, value);
}

export function clearManagementToken() {
  globalThis.sessionStorage?.removeItem(tokenKey);
}
