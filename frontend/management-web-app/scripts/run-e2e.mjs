import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdirSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import {chromium} from '@playwright/test';

const root = resolve('../..');
const evidenceDir = resolve(root, 'integration/layer5/evidence');
const screenshotDir = resolve(evidenceDir, 'screenshots');
const apiUrl = 'http://127.0.0.1:8011/api/management/v1/connectors';
mkdirSync(screenshotDir, {recursive: true});

async function reachable(url) {
  try { return (await fetch(url)).ok; } catch { return false; }
}

async function waitFor(url) {
  for (let attempt = 0; attempt < 40; attempt += 1) {
    if (await reachable(url)) return;
    await new Promise((resolveWait) => setTimeout(resolveWait, 250));
  }
  throw new Error(`Server did not become ready: ${url}`);
}

const children = [];
if (!await reachable(apiUrl)) {
  children.push(spawn(resolve(root, '.venv/Scripts/python.exe'), [resolve(root, 'scripts/run_management_gateway_preview.py')], {cwd: root, stdio: 'ignore', env: {...process.env, MANAGEMENT_PREVIEW_PORT: '8011'}}));
}
if (!await reachable('http://127.0.0.1:4173/dashboard')) {
  children.push(spawn(process.execPath, [resolve('node_modules/vite/bin/vite.js'), 'preview', '--host', '127.0.0.1'], {cwd: process.cwd(), stdio: 'ignore', env: {...process.env, MANAGEMENT_API_TARGET: 'http://127.0.0.1:8011'}}));
}

let browser;
const evidence = {status: 'failed', viewports: [], network: []};
try {
  await Promise.all([waitFor(apiUrl), waitFor('http://127.0.0.1:4173/dashboard')]);
  browser = await chromium.launch({headless: true});
  for (const profile of [{name: 'desktop', width: 1440, height: 1000}, {name: 'narrow', width: 390, height: 844}]) {
    const context = await browser.newContext({viewport: {width: profile.width, height: profile.height}});
    const page = await context.newPage();
    const requests = [];
    const browserRequests = [];
    page.on('request', (request) => {
      browserRequests.push(request.url());
      if (request.url().includes('/api/')) requests.push(`${request.method()} ${new URL(request.url()).pathname}`);
    });
    await page.goto('http://127.0.0.1:4173/dashboard');
    await page.getByRole('heading', {name: 'Tổng quan nền tảng'}).waitFor();
    assert.equal(await page.getByText('15').count(), 1);
    await Promise.all([
      page.waitForResponse((response) => response.url().endsWith('/api/management/v1/dashboard')),
      page.getByRole('button', {name: 'Làm mới'}).click(),
    ]);
    let audit = await new AxeBuilder({page}).analyze();
    assert.deepEqual(audit.violations.filter((item) => ['serious', 'critical'].includes(item.impact || '')), []);
    await page.screenshot({path: resolve(screenshotDir, `dashboard-${profile.name}.png`), fullPage: true});

    await page.goto('http://127.0.0.1:4173/connectors');
    await page.getByTestId('connector-card').first().waitFor();
    assert.equal(await page.getByTestId('connector-card').count(), 15);
    await page.screenshot({path: resolve(screenshotDir, `connector-catalog-${profile.name}.png`), fullPage: true});
    await page.getByRole('link', {name: /Xem chi tiết/}).nth(10).click();
    await page.getByText('Chưa thể tạo kết nối').waitFor();
    assert.equal(await page.getByRole('button', {name: /Tạo kết nối/}).count(), 0);
    audit = await new AxeBuilder({page}).analyze();
    assert.deepEqual(audit.violations.filter((item) => ['serious', 'critical'].includes(item.impact || '')), []);
    await page.screenshot({path: resolve(screenshotDir, `connector-detail-${profile.name}.png`), fullPage: true});

    await page.goto('http://127.0.0.1:4173/sources');
    await page.getByRole('heading', {name: 'Nguồn dữ liệu'}).waitFor();
    assert.equal(await page.getByRole('button', {name: 'Tạo nguồn'}).isEnabled(), true);
    await page.screenshot({path: resolve(screenshotDir, `sources-${profile.name}.png`), fullPage: true});
    await page.goto('http://127.0.0.1:4173/sources');
    await page.getByRole('button', {name: 'Tạo nguồn'}).click();
    await page.getByRole('heading', {name: 'Tạo nguồn dữ liệu'}).waitFor();
    await page.locator('.ant-steps').waitFor();
    assert.equal(await page.getByRole('button', {name: 'Tiếp tục'}).isEnabled(), true);
    await page.screenshot({path: resolve(screenshotDir, `source-wizard-${profile.name}.png`), fullPage: true});
    await page.getByRole('button', {name: /Tiếp tục/}).click();
    await page.locator('[aria-label="Mã nguồn"]').fill('atlas-e2e');
    await page.locator('[aria-label="Tên hiển thị"]').fill('Atlas E2E');
    await page.locator('[aria-label="Technical owner"]').fill('data-team');
    await page.getByRole('button', {name: /Tiếp tục/}).click();
    await page.locator('[aria-label="Atlas username"]').fill('atlas-reader');
    await page.locator('[aria-label="Atlas password"]').fill('browser-only-secret');
    assert.equal(await page.locator('[aria-label="Authentication database"]').inputValue(), 'admin');
    await page.getByRole('button', {name: /Quay lại/}).click();
    assert.equal(await page.locator('[aria-label="Mã nguồn"]').inputValue(), 'atlas-e2e');
    assert.equal(await page.locator('[aria-label="Tên hiển thị"]').inputValue(), 'Atlas E2E');
    await page.getByRole('button', {name: /Tiếp tục/}).click();
    assert.equal(await page.locator('[aria-label="Atlas username"]').inputValue(), 'atlas-reader');
    assert.equal(await page.locator('[aria-label="Atlas password"]').inputValue(), 'browser-only-secret');
    await page.getByRole('button', {name: /Tiếp tục/}).click();
    await page.locator('[aria-label="Atlas SRV host"]').fill('cluster0.example.mongodb.net');
    await page.locator('[aria-label="Database"]').fill('sales');
    await page.locator('[aria-label="Chỉ include collections"]').fill('orders,customers');
    await page.getByRole('button', {name: /Quay lại/}).click();
    await page.getByRole('button', {name: /Tiếp tục/}).click();
    assert.equal(await page.locator('[aria-label="Atlas SRV host"]').inputValue(), 'cluster0.example.mongodb.net');
    assert.equal(await page.locator('[aria-label="Database"]').inputValue(), 'sales');
    assert.equal(await page.locator('[aria-label="Chỉ include collections"]').inputValue(), 'orders,customers');

    await page.goto('http://127.0.0.1:4173/sources');
    await page.getByRole('button', {name: 'Tạo nguồn'}).click();
    await page.getByRole('heading', {name: 'Tạo nguồn dữ liệu'}).waitFor();
    await page.locator('.ant-select-content').click();
    await page.locator('.ant-select-item-option', {hasText: 'Google Drive'}).click();
    await page.getByRole('button', {name: /Tiếp tục/}).click();
    await page.locator('[aria-label="Mã nguồn"]').fill(`drive-e2e-${profile.name}`);
    await page.locator('[aria-label="Tên hiển thị"]').fill(`Drive E2E ${profile.name}`);
    await page.locator('[aria-label="Technical owner"]').fill('data-team');
    await page.getByRole('button', {name: /Tiếp tục/}).click();
    const serviceAccount = JSON.stringify({
      type: 'service_account',
      client_email: 'drive-reader@example.test',
      private_key: '-----BEGIN PRIVATE KEY-----\nBROWSER-SYNTHETIC\n-----END PRIVATE KEY-----\n',
      token_uri: 'https://oauth2.googleapis.com/token',
    });
    await page.locator('[aria-label="Service Account JSON"]').fill(serviceAccount);
    await page.getByText(/client_email: drive-reader@example.test/).waitFor();
    await page.getByRole('button', {name: /Tiếp tục/}).click();
    await page.locator('[aria-label="Root folder IDs"]').fill('root-a,root-b');
    await page.locator('[aria-label="Shared Drive ID"]').fill('shared-e2e');
    await page.locator('[aria-label="MIME types"]').fill('application/pdf,text/csv');
    await page.getByRole('button', {name: /Tiếp tục/}).click();
    assert.equal(await page.getByText(/BROWSER-SYNTHETIC/).count(), 0);
    await page.getByRole('button', {name: 'Tạo nguồn'}).click();
    await page.getByText(/DRAFT · validation\/discovery NOT_RUN/).waitFor();
    assert.equal(await page.getByText(/BROWSER-SYNTHETIC/).count(), 0);
    await page.getByRole('button', {name: 'Mở chi tiết nguồn'}).click();
    await page.getByText(`drive-e2e-${profile.name}`, {exact: false}).waitFor();
    await page.reload();
    await page.getByText(`drive-e2e-${profile.name}`, {exact: false}).waitFor();
    assert.equal(await page.getByText(/BROWSER-SYNTHETIC/).count(), 0);
    const validationAccepted = page.waitForResponse(response => response.request().method() === 'POST' && response.url().includes('/actions/validate'));
    await page.getByRole('button', {name: 'Validate'}).click();
    const validationRun = await (await validationAccepted).json();
    await page.waitForFunction(async runId => (await (await fetch(`/api/management/v1/runs/${runId}`, {headers: {'X-Organization-ID': 'thesis-org'}})).json()).state === 'SUCCEEDED', validationRun.run_id);
    await page.reload();
    const discoveryAccepted = page.waitForResponse(response => response.request().method() === 'POST' && response.url().includes('/actions/discover'));
    await page.getByRole('button', {name: 'Discover'}).click();
    const discoveryRun = await (await discoveryAccepted).json();
    await page.waitForFunction(async runId => (await (await fetch(`/api/management/v1/runs/${runId}`, {headers: {'X-Organization-ID': 'thesis-org'}})).json()).state === 'SUCCEEDED', discoveryRun.run_id);
    await page.waitForFunction(async () => {
      const sourceId = globalThis.location.pathname.split('/').at(-1);
      const response = await fetch(`/api/management/v1/sources/${sourceId}`, {headers: {'X-Organization-ID': 'thesis-org'}});
      const source = await response.json();
      return Array.isArray(source.assets) && source.assets.length > 0;
    });
    await page.reload();
    await page.getByRole('tab', {name: 'Data model / Assets'}).evaluate(element => element.click());
    await page.getByText('Google Drive metadata tree', {exact: true}).waitFor();
    assert.ok(await page.getByText('ELIGIBLE', {exact: true}).count() > 0);
    assert.ok(await page.getByText('NEEDS_REVIEW', {exact: true}).count() > 0);
    assert.ok(await page.getByText('OUT_OF_SCOPE', {exact: true}).count() > 0);
    await page.getByText('report.pdf', {exact: true}).click();
    await page.getByText('MIME_ALLOWED_FOR_LAYER2_HANDOFF', {exact: true}).waitFor();
    assert.equal(await page.getByText(/BROWSER-SYNTHETIC/).count(), 0);
    await page.screenshot({path: resolve(screenshotDir, `drive-assets-${profile.name}.png`), fullPage: true});
    await page.reload();
    await page.getByRole('tab', {name: 'Data model / Assets'}).evaluate(element => element.click());
    await page.getByText('Google Drive metadata tree', {exact: true}).waitFor();
    assert.ok(await page.getByText('report.pdf', {exact: true}).count() > 0);
    for (const operational of [
      {path: 'assets', heading: 'Tài sản dữ liệu chưa khả dụng'},
      {path: 'operations/runs', heading: 'Vận hành / Runs chưa khả dụng'},
      {path: 'approvals', heading: 'Phê duyệt chưa khả dụng'},
      {path: 'audit', heading: 'Nhật ký kiểm toán chưa khả dụng'},
    ]) {
      await page.goto(`http://127.0.0.1:4173/${operational.path}`);
      await page.getByText(operational.heading, {exact: true}).waitFor();
      await page.keyboard.press('Tab');
      assert.notEqual(await page.evaluate(() => globalThis.document.activeElement?.tagName), 'BODY');
      audit = await new AxeBuilder({page}).analyze();
      assert.deepEqual(audit.violations.filter((item) => ['serious', 'critical'].includes(item.impact || '')), []);
      await page.screenshot({path: resolve(screenshotDir, `${operational.path.replace('/', '-')}-${profile.name}.png`), fullPage: true});
    }
    assert.ok(requests.every((request) => request.includes('/api/management/v1/')));
    assert.ok(!browserRequests.some((request) => /googleapis|download|export|alt=media/i.test(request)));
    evidence.viewports.push(profile.name);
    evidence.network.push(...requests);
    await context.close();
  }
  evidence.status = 'passed';
  writeFileSync(resolve(evidenceDir, 'l5-m02-browser-e2e.json'), `${JSON.stringify(evidence, null, 2)}\n`);
  console.log(`Browser E2E PASS: ${evidence.viewports.join(', ')}; ${evidence.network.length} management requests; 20 screenshots.`);
} finally {
  if (browser) await browser.close();
  for (const child of children) child.kill();
}
