import { expect } from '@playwright/test';
import { Given, When, Then, seedUser } from './fixtures.js';

Given('I am logged in to the employee portal as {string}', async ({ employee }, testId) => {
  const { email, password } = seedUser(testId);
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
