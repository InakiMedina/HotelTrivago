import { defineConfig, devices } from '@playwright/test';
import { fileURLToPath } from 'node:url';
import { defineBddConfig } from 'playwright-bdd';

// Scenarios tagged @wip are not automated yet and are not generated.
const testDir = defineBddConfig({
  features: 'features/**/*.feature',
  steps: 'steps/**/*.js',
  tags: 'not @wip',
});

export default defineConfig({
  testDir,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: process.env.BASE_URL ?? 'http://localhost:5173',
    testIdAttribute: 'data-testid',
    trace: 'on-first-retry',
  },
  projects: [{ name: 'firefox', use: { ...devices['Desktop Firefox'] } }],
  // Starts the Vite frontend unless one is already running on :5173.
  // With BASE_URL set (e.g. in Docker) the frontend is already up.
  webServer: process.env.BASE_URL ? undefined : {
    command: 'npm run dev',
    cwd: fileURLToPath(new URL('../frontend', import.meta.url)),
    url: 'http://localhost:5173/client/',
    reuseExistingServer: !process.env.CI,
  },
});
