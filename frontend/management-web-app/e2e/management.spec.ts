import AxeBuilder from '@axe-core/playwright';
import {expect, test} from '@playwright/test';

const evidenceDir = '../../integration/layer5/evidence/screenshots';

test('dashboard reads the gateway and exposes honest unavailable summaries', async ({page}, testInfo) => {
  const requests: string[] = [];
  page.on('request', (request) => {
    if (request.url().includes('/api/')) requests.push(`${request.method()} ${new URL(request.url()).pathname}`);
  });
  await page.goto('/dashboard');
  await expect(page.getByRole('heading', {name: 'Tổng quan nền tảng'})).toBeVisible();
  await expect(page.getByText('15')).toBeVisible();
  await expect(page.getByText('Gateway chưa cung cấp hoạt động gần đây.')).toBeVisible();
  await page.getByRole('button', {name: 'Làm mới'}).click();
  await expect.poll(() => requests.length).toBeGreaterThan(1);
  expect(requests.every((request) => request.startsWith('GET /api/management/v1/'))).toBe(true);
  const accessibility = await new AxeBuilder({page}).analyze();
  expect(accessibility.violations.filter((item) => ['serious', 'critical'].includes(item.impact || ''))).toEqual([]);
  await page.screenshot({path: `${evidenceDir}/dashboard-${testInfo.project.name}.png`, fullPage: true});
});

test('catalog shows 15 connectors and catalog-only detail has no wizard path', async ({page}, testInfo) => {
  const requests: string[] = [];
  page.on('request', (request) => {
    if (request.url().includes('/api/')) requests.push(`${request.method()} ${new URL(request.url()).pathname}`);
  });
  await page.goto('/connectors');
  await expect(page.getByTestId('connector-card')).toHaveCount(15);
  await expect(page.getByText('15 / 15 connectors')).toBeVisible();
  await page.getByRole('link', {name: /Xem chi tiết/}).nth(10).click();
  await expect(page.getByText('Chưa thể tạo kết nối')).toBeVisible();
  await expect(page.getByRole('button', {name: /Tạo kết nối/})).toHaveCount(0);
  expect(requests.every((request) => request.startsWith('GET /api/management/v1/'))).toBe(true);
  expect(requests.some((request) => /discover|validate|publish/.test(request))).toBe(false);
  const accessibility = await new AxeBuilder({page}).analyze();
  expect(accessibility.violations.filter((item) => ['serious', 'critical'].includes(item.impact || ''))).toEqual([]);
  await page.screenshot({path: `${evidenceDir}/connector-detail-${testInfo.project.name}.png`, fullPage: true});
});
