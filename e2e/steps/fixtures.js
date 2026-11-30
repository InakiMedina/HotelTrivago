import { test as base, createBdd } from 'playwright-bdd';
import { mockApi } from '../mocks/api.js';
import { ClientPortal } from '../pages/ClientPortal.js';
import { EmployeePortal } from '../pages/EmployeePortal.js';

export const API_URL = process.env.API_URL ?? 'http://127.0.0.1:8000';

export const test = base.extend({
  // Shared state between the steps of one scenario.
  ctx: async ({}, use) => use({}),
  // Scenarios tagged @mocked run against the fake backend in mocks/api.js.
  mockedApi: [
    async ({ page, $tags }, use) => {
      if ($tags.includes('@mocked')) await mockApi(page);
      await use();
    },
    { auto: true },
  ],
  client: async ({ page }, use) => use(new ClientPortal(page)),
  employee: async ({ page }, use) => use(new EmployeePortal(page)),
});

export const { Given, When, Then } = createBdd(test);
