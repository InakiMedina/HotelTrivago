import { Given } from './fixtures.js';

Given('the network is down', async ({ page }) => {
  await page.route('**/api/**', (route) => route.abort('internetdisconnected'));
});

Given('the server fails', async ({ page }) => {
  await page.route('**/api/**', (route) =>
    route.fulfill({ status: 500, contentType: 'application/json', body: '{"error":"Internal Server Error"}' }),
  );
});
