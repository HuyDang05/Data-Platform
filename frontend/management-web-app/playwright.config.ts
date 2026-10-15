import {defineConfig, devices} from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  reporter: [['list'], ['json', {outputFile: '../../integration/layer5/evidence/playwright-results.json'}]],
  use: {baseURL: 'http://127.0.0.1:4173', trace: 'retain-on-failure'},
  projects: [
    {name: 'desktop', use: {...devices['Desktop Chrome'], browserName: 'chromium'}},
    {name: 'narrow', use: {browserName: 'chromium', viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true}},
  ],
  webServer: [
    {
      command: '..\\..\\.venv\\Scripts\\python.exe ../../scripts/run_management_gateway_preview.py',
      url: 'http://127.0.0.1:8000/api/management/v1/dashboard',
      reuseExistingServer: true,
      timeout: 30_000,
    },
    {command: 'npm run preview', url: 'http://127.0.0.1:4173', reuseExistingServer: true},
  ],
});
