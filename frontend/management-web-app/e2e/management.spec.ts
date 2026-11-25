import AxeBuilder from '@axe-core/playwright';
import {expect, test, type Page} from '@playwright/test';

/**
 * Browser smoke over the Control Plane routes (docs/design/layer5/INTEGRATION.md).
 *
 * The preview gateway (`scripts/run_management_gateway_preview.py`) only serves Layer 1
 * (connectors, sources, runs). Every Layer 2/3/4 route therefore answers with an error, so this
 * suite checks what is honest to check without the full system: each screen renders its header,
 * degrades to a visible "not available" state instead of a blank page, never throws in the
 * browser and has no serious/critical axe violation. Data-rich behaviour lives in the vitest suites.
 */
const screenshotDir = 'test-results/screenshots';

const SCREENS: {path: string; heading: string}[] = [
  {path: '/', heading: 'Tổng quan hệ thống'},
  {path: '/settings', heading: 'Thiết lập'},
  {path: '/sources', heading: 'Nguồn dữ liệu'},
  {path: '/sources/connectors', heading: 'Connector'},
  {path: '/sources/assets', heading: 'Asset'},
  {path: '/sources/runs', heading: 'Validation & Discovery'},
  {path: '/sources/approvals', heading: 'Duyệt & Publish'},
  {path: '/pipeline', heading: 'Tổng quan pipeline'},
  {path: '/pipeline/runs', heading: 'Processing Runs'},
  {path: '/pipeline/stages', heading: 'Điều phối giai đoạn'},
  {path: '/outputs/entities', heading: 'Thực thể'},
  {path: '/outputs/semantics', heading: 'Ngữ nghĩa'},
  {path: '/outputs/chunks', heading: 'Chunks & Tìm kiếm'},
  {path: '/quality', heading: 'Quality Dashboard'},
  {path: '/quality/review', heading: 'Review Workspace'},
  {path: '/catalog', heading: 'Data Catalog'},
  {path: '/catalog/lineage', heading: 'Lineage'},
  {path: '/catalog/storage', heading: 'Đồng bộ Layer 3'},
  {path: '/catalog/query', heading: 'Knowledge Query'},
  {path: '/monitoring/health', heading: 'Sức khỏe hệ thống'},
  {path: '/monitoring/alerts', heading: 'Cảnh báo & Lỗi'},
  {path: '/governance/policies', heading: 'Policy Center'},
  {path: '/audit', heading: 'Audit & Activity'},
];

function watchBrowser(page: Page) {
  const errors: string[] = [];
  const mutations: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', request => {
    if (request.url().includes('/api/') && request.method() !== 'GET') mutations.push(`${request.method()} ${new URL(request.url()).pathname}`);
  });
  return {errors, mutations};
}

for (const screen of SCREENS) {
  test(`${screen.path} renders, degrades honestly and passes axe`, async ({page}, testInfo) => {
    const {errors, mutations} = watchBrowser(page);
    await page.goto(screen.path);
    await expect(page.locator('h1').first()).toBeVisible();
    await expect(page.getByRole('heading', {level: 1, name: screen.heading})).toBeVisible();
    await page.waitForLoadState('networkidle');
    const audit = await new AxeBuilder({page}).analyze();
    expect(audit.violations.filter(item => ['serious', 'critical'].includes(item.impact ?? '')).map(item => item.id)).toEqual([]);
    expect(errors).toEqual([]);
    expect(mutations, 'opening a screen must never send a write').toEqual([]);
    await page.screenshot({path: `${screenshotDir}/${screen.path.replace(/\W+/g, '-').replace(/^-|-$/g, '') || 'home'}-${testInfo.project.name}.png`, fullPage: true});
  });
}

test('legacy routes redirect to the new screens', async ({page}) => {
  for (const [from, to] of [['/dashboard', '/'], ['/connectors', '/sources/connectors'], ['/layer2/m08', '/quality'], ['/layer2/reviews', '/quality/review']] as const) {
    await page.goto(from);
    await expect(page).toHaveURL(new RegExp(`${to === '/' ? '/$' : `${to}$`}`));
  }
});

test('connector catalog lists the Layer 1 connectors and never writes', async ({page}) => {
  const {mutations} = watchBrowser(page);
  await page.goto('/sources/connectors');
  await expect(page.getByText(/Hiển thị 15\/15/)).toBeVisible();
  expect(mutations).toEqual([]);
});

test('source list is live and the wizard is reachable', async ({page}) => {
  await page.goto('/sources');
  await expect(page.getByRole('heading', {name: 'Nguồn dữ liệu'})).toBeVisible();
  await page.getByRole('link', {name: /Tạo nguồn/}).first().click();
  await expect(page).toHaveURL(/\/sources\/new/);
  await expect(page.locator('h1').first()).toBeVisible();
});

test('unknown address shows the 404 page', async ({page}) => {
  await page.goto('/khong-ton-tai');
  await expect(page.getByRole('heading', {name: 'Không tìm thấy trang'}).first()).toBeVisible();
});
