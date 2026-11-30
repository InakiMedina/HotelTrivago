import { Given } from './fixtures.js';

Given('the network is down', async ({ page }) => {
  await page.route('**/api/**', (route) => route.abort('internetdisconnected'));
});

// Same answer the API gives on an unexpected error (backend/src/core/errors.py).
Given('the server fails', async ({ page }) => {
  await page.route('**/api/**', (route) =>
    route.fulfill({
      status: 500,
      contentType: 'application/json',
      body: JSON.stringify({
        error: 'Something went wrong on our side. Please try again.',
        code: 'internal_error',
      }),
    }),
  );
});
