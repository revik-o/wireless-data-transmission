import { defineConfig, devices } from '@playwright/test';

const developmentServerPort = 4200;
const isContinuousIntegration = Boolean(process.env['CI']);

export default defineConfig({
  testDir: './end-to-end',
  outputDir: './test-results',
  fullyParallel: true,
  forbidOnly: isContinuousIntegration,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: `http://localhost:${developmentServerPort}`,
    viewport: { width: 1280, height: 800 },
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'], viewport: { width: 1280, height: 800 } },
    },
  ],
  webServer: {
    command: `npx ng serve --port ${developmentServerPort}`,
    url: `http://localhost:${developmentServerPort}`,
    reuseExistingServer: !isContinuousIntegration,
    timeout: 120_000,
  },
});
