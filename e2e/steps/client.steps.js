import { expect } from '@playwright/test';
import { SEED_USERS } from '../mocks/api.js';
import { Given, When, Then } from './fixtures.js';

const seedUser = (testId) => SEED_USERS.find((u) => u.test_id === testId);

Given('I am on the client registration page', async ({ client }) => {
  await client.open('/client/#register');
});

Given('I am on the client login page', async ({ client }) => {
  await client.open('/client/#login');
});

Given('I am logged in as {string}', async ({ client }, testId) => {
  const { email, password } = seedUser(testId);
  await client.login(email, password);
  await expect(client.byTestId('logout-btn')).toBeVisible();
});

When('I register with {string} and {string}', async ({ client }, email, password) => {
  await client.register(email, password);
});

When('I log in with {string} and {string}', async ({ client }, email, password) => {
  await client.submitLogin(email, password);
});

When('I log out', async ({ client }) => {
  await client.logout();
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
