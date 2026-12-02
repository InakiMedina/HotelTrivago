import { afterEach, beforeEach, describe, expect, test } from 'vitest';
import {
  cleanupPortal,
  mountPortal,
  navigateHash,
  submitForm,
  waitFor,
} from './helpers/dom.js';
import { createMockBackend } from './helpers/mockApi.js';

async function loginEmployee(email, password) {
  await waitFor(() => {
    expect(
      document.querySelector('[data-testid="employee-login-form"]')
    ).not.toBeNull();
  });

  document.querySelector('[data-testid="employee-login-email"]').value = email;
  document.querySelector('[data-testid="employee-login-password"]').value =
    password;
  submitForm('[data-testid="employee-login-form"]');
}

describe('Employee Portal — Happy Path Mock Tests', () => {
  let mockBackend;

  beforeEach(() => {
    mockBackend = createMockBackend();
  });

  afterEach(() => {
    cleanupPortal();
  });

  test('Booking Staff (booking_staff): logs in, assigns vacant/clean room 201, and views housekeeping', async () => {
    await mountPortal('employee', '#login');
    await loginEmployee('booking1@example.com', 'Booking1Pass');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="check-in-view"]')
      ).not.toBeNull();
      expect(
        document.querySelector('[data-testid="employee-user-badge"]')
          .textContent
      ).toContain('Booking Staff');
    });

    // Assign room 201 (vacant + clean)
    document.querySelector('[data-testid="ci-input-guest"]').value =
      'Client One';
    document.querySelector('[data-testid="ci-select-unit"]').value = '201';
    submitForm('[data-testid="assign-room-form"]');

    await waitFor(() => {
      const success = document.querySelector('[data-testid="checkin-success"]');
      expect(success.hidden).toBe(false);
      expect(success.textContent).toContain('Room 201 assigned successfully');
    });

    expect(mockBackend.checkIns).toEqual([
      { room_unit_id: '201', guest_name: 'Client One' },
    ]);

    // View Housekeeping in read-only mode
    navigateHash('#housekeeping');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="housekeeping-view"]')
      ).not.toBeNull();
      expect(
        document.querySelector('[data-testid="hk-readonly-notice"]')
      ).not.toBeNull();
    });
  });

  test('Cleaning Staff (cleaning_staff): logs in and transitions room 203 from dirty to cleaning to clean', async () => {
    await mountPortal('employee', '#login');
    await loginEmployee('cleaning1@example.com', 'Cleaning1Pass');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="housekeeping-view"]')
      ).not.toBeNull();
      expect(
        document.querySelector('[data-testid="hk-status-203"]').textContent
      ).toBe('dirty');
    });

    // Start cleaning room 203
    document.querySelector('[data-testid="hk-start-203"]').click();

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="hk-status-203"]').textContent
      ).toBe('cleaning');
    });

    // Finish cleaning room 203 (vacant -> clean)
    document.querySelector('[data-testid="hk-finish-203"]').click();

    await waitFor(() => {
      expect(document.querySelector('[data-testid="hk-row-203"]')).toBeNull();
    });

    // Confirm room 203 is now marked clean under All Rooms
    document.querySelector('[data-testid="hk-filter-all"]').click();

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="hk-status-203"]').textContent
      ).toBe('clean');
    });
  });

  test('Administrator (admin): logs in, creates a new room category, and views Staff & Payroll', async () => {
    await mountPortal('employee', '#login');
    await loginEmployee('admin@example.com', 'AdminPass123');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="room-management-view"]')
      ).not.toBeNull();
      expect(document.querySelectorAll('[data-testid^="rm-row-"]').length).toBe(
        5
      );
    });

    // Create new room category (FR-14)
    document.querySelector('[data-testid="rm-input-name"]').value =
      'Presidential Suite';
    document.querySelector('[data-testid="rm-select-type"]').value = 'suite';
    document.querySelector('[data-testid="rm-input-price"]').value = '3500';
    document.querySelector('[data-testid="rm-input-max-guests"]').value = '4';
    document.querySelector('[data-testid="rm-input-beds"]').value =
      '2 King Beds';
    document.querySelector('[data-testid="rm-input-description"]').value =
      'Top-floor panoramic suite.';
    submitForm('[data-testid="room-crud-form"]');

    await waitFor(() => {
      const createdRow = document.querySelector('[data-testid="rm-row-R-006"]');
      expect(createdRow).not.toBeNull();
      expect(createdRow.textContent).toContain('Presidential Suite');
      expect(createdRow.textContent).toContain('$3500 MXN');
    });

    // Open Staff & Payroll section
    navigateHash('#staff');

    await waitFor(() => {
      const staffView = document.querySelector('[data-testid="staff-view"]');
      expect(staffView).not.toBeNull();
      expect(staffView.textContent).toContain('Booking Staff One');
      expect(staffView.textContent).toContain('Cleaning Staff One');
    });
  });
});
