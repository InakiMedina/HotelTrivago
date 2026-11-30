import { expect } from '@playwright/test';
import { SEED_USERS } from '../mocks/api.js';
import { Given, When, Then } from './fixtures.js';

Given('I am logged in to the employee portal as {string}', async ({ employee }, testId) => {
  const { email, password } = SEED_USERS.find((u) => u.test_id === testId);
  await employee.login(email, password);
  await expect(employee.byTestId('employee-login-view')).toBeHidden();
});

When('I open the {string} section of the employee portal', async ({ employee, ctx }, section) => {
  ctx.section = section;
  await employee.openSection(section);
});

Then('access is allowed', async ({ employee, ctx }) => {
  await expect(employee.sectionView(ctx.section)).toBeVisible();
  await expect(employee.byTestId('access-denied')).toBeHidden();
});

Then('access is denied', async ({ employee, ctx }) => {
  await expect(employee.byTestId('access-denied')).toBeVisible();
  await expect(employee.sectionView(ctx.section)).toBeHidden();
});
