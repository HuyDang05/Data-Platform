import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdirSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import {chromium} from '@playwright/test';

const root = resolve('../..');
const evidenceDir = resolve(root, 'integration/layer5/evidence');
const screenshotDir = resolve(evidenceDir, 'screenshots');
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
if (!await reachable('http://127.0.0.1:8000/api/management/v1/dashboard')) {
  children.push(spawn(resolve(root, '.venv/Scripts/python.exe'), [resolve(root, 'scripts/run_management_gateway_preview.py')], {cwd: root, stdio: 'ignore'}));
}
if (!await reachable('http://127.0.0.1:4173/dashboard')) {
  children.push(spawn(process.execPath, [resolve('node_modules/vite/bin/vite.js'), 'preview', '--host', '127.0.0.1'], {cwd: process.cwd(), stdio: 'ignore'}));
}

let browser;
const evidence = {status: 'failed', viewports: [], network: []};
try {
  await Promise.all([waitFor('http://127.0.0.1:8000/api/management/v1/dashboard'), waitFor('http://127.0.0.1:4173/dashboard')]);
  browser = await chromium.launch({headless: true});
  for (const profile of [{name: 'desktop', width: 1440, height: 1000}, {name: 'narrow', width: 390, height: 844}]) {
    const context = await browser.newContext({viewport: {width: profile.width, height: profile.height}});
    const page = await context.newPage();
    const requests = [];
    page.on('request', (request) => {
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
    await page.getByText('Chưa có nguồn dữ liệu').waitFor();
    assert.equal(await page.getByRole('button', {name: 'Tạo nguồn'}).isEnabled(), true);
    await page.screenshot({path: resolve(screenshotDir, `sources-${profile.name}.png`), fullPage: true});
    await page.goto('http://127.0.0.1:4173/sources/new');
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
    assert.ok(requests.every((request) => request.startsWith('GET /api/management/v1/')));
    assert.ok(!requests.some((request) => /discover|validate|publish/.test(request)));
    evidence.viewports.push(profile.name);
    evidence.network.push(...requests);
    await context.close();
  }
  evidence.status = 'passed';
  writeFileSync(resolve(evidenceDir, 'l5-m02-browser-e2e.json'), `${JSON.stringify(evidence, null, 2)}\n`);
  console.log(`Browser E2E PASS: ${evidence.viewports.join(', ')}; ${evidence.network.length} management GET requests; 18 screenshots.`);
} finally {
  if (browser) await browser.close();
  for (const child of children) child.kill();
}
