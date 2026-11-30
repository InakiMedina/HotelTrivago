import { expect } from '@playwright/test';
import { API_URL, Given, When, Then, seedUser } from './fixtures.js';

Given('I am on the client registration page', async ({ client }) => {
  await client.open('/client/#register');
});

Given('I am on the client login page', async ({ client }) => {
  await client.open('/client/#login');
});

Given('I am logged in as {string}', async ({ client, page, ctx }, testId) => {
  const { email, password } = seedUser(testId);
  await client.login(email, password);
  await expect(client.byTestId('logout-btn')).toBeVisible();
  ctx.token = await page.evaluate(() => localStorage.getItem('hoteltrivago_token'));
});

When('I register with {string} and {string}', async ({ client }, email, password) => {
  await client.register(email, password);
});

// A new address on every run, so the scenario does not depend on a clean database.
When('I register with a new email and {string}', async ({ client, ctx }, password) => {
  ctx.email = `newuser-${Date.now()}@example.com`;
  await client.register(ctx.email, password);
});

When('I log in with {string} and {string}', async ({ client }, email, password) => {
  await client.submitLogin(email, password);
});

When('I log out', async ({ client }) => {
  await client.logout();
  await expect(client.byTestId('nav-login')).toBeVisible();
});

When('I open the client portal', async ({ client }) => {
  await client.open('/client/');
});

When('I open the detail page of room {string}', async ({ client }, roomId) => {
  await client.openRoom(roomId);
});

Then('my account is created', async ({ client }) => {
  await expect(client.byTestId('register-success')).toBeVisible();
});

Then('I can log in with {string} and {string}', async ({ client }, email, password) => {
  await client.login(email, password);
  await expect(client.byTestId('logout-btn')).toBeVisible();
});

Then('I can log in with that email and {string}', async ({ client, ctx }, password) => {
  await client.login(ctx.email, password);
  await expect(client.byTestId('logout-btn')).toBeVisible();
});

Then('my old session token is rejected', async ({ request, ctx }) => {
  const response = await request.get(`${API_URL}/api/auth/me`, {
    headers: { Authorization: `Bearer ${ctx.token}` },
  });
  expect(response.status()).toBe(401);
});

Then('I am on the login page', async ({ client }) => {
  await expect(client.byTestId('login-view')).toBeVisible();
  await expect(client.byTestId('nav-login')).toBeVisible();
});

Then('I see the error {string}', async ({ page }, message) => {
  await expect(page.locator('.alert-error:visible')).toContainText(message);
});

Then('I see a {string} button', async ({ page }, name) => {
  await expect(page.getByRole('button', { name })).toBeVisible();
});

Then('I see {int} photos', async ({ client }, count) => {
  await expect(client.byTestId('room-photos').locator('img')).toHaveCount(count);
});

Then('I see the amenities {string}', async ({ client }, amenities) => {
  await expect(client.byTestId('room-detail-amenities')).toHaveText(amenities);
});

Then('I see the price {string} per night', async ({ client }, price) => {
  await expect(client.byTestId('room-detail-price')).toContainText(price);
});

Then('I see the message {string}', async ({ client }, message) => {
  await expect(client.byTestId('room-not-found')).toContainText(message);
});
