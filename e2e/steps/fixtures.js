import { readFileSync } from 'node:fs';
import { test as base, createBdd } from 'playwright-bdd';
import { ClientPortal } from '../pages/ClientPortal.js';
import { EmployeePortal } from '../pages/EmployeePortal.js';

export const API_URL = process.env.API_URL ?? 'http://127.0.0.1:8000';

// Test users U-01 to U-05 come from the DB seed the backend loads.
const SEED_USERS = JSON.parse(
  readFileSync(new URL('../../backend/src/db/seed_data/users.json', import.meta.url)),
);
export const seedUser = (testId) => SEED_USERS.find((u) => u.test_id === testId);

export const test = base.extend({
  // Shared state between the steps of one scenario.
  ctx: async ({}, use) => use({}),
  client: async ({ page }, use) => use(new ClientPortal(page)),
  employee: async ({ page }, use) => use(new EmployeePortal(page)),
});

export const { Given, When, Then } = createBdd(test);
