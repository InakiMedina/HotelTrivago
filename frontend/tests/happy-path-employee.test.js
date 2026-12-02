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

  test('Booking Staff (booking_staff): sees only allowed tabs, assigns room 201, and views housekeeping', async () => {
    await mountPortal('employee', '#login');

    expect(
      document.querySelector('[data-testid="nav-room-management"]').hidden
    ).toBe(true);
    expect(document.querySelector('[data-testid="nav-check-in"]').hidden).toBe(
      true
    );
    expect(
      document.querySelector('[data-testid="nav-housekeeping"]').hidden
    ).toBe(true);
    expect(document.querySelector('[data-testid="nav-staff"]').hidden).toBe(
      true
    );

    await loginEmployee('booking1@example.com', 'Booking1Pass');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="check-in-view"]')
      ).not.toBeNull();
      expect(
        document.querySelector('[data-testid="employee-user-badge"]').textContent
      ).toContain('Booking Staff');
    });

    expect(
      document.querySelector('[data-testid="nav-room-management"]').hidden
    ).toBe(true);
    expect(document.querySelector('[data-testid="nav-check-in"]').hidden).toBe(
      false
    );
    expect(
      document.querySelector('[data-testid="nav-housekeeping"]').hidden
    ).toBe(false);
    expect(document.querySelector('[data-testid="nav-staff"]').hidden).toBe(
      true
    );

    document.querySelector('[data-testid="ci-input-guest"]').value = 'RES-001';
    document.querySelector('[data-testid="ci-select-unit"]').value = '201';
    submitForm('[data-testid="assign-room-form"]');

    await waitFor(() => {
      const success = document.querySelector('[data-testid="checkin-success"]');
      expect(success.hidden).toBe(false);
      expect(success.textContent).toContain('Room 201 assigned successfully');
    });

    expect(mockBackend.checkIns).toEqual([
      { reservation_id: 'RES-001', room_unit_id: '201' },
    ]);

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

  test('Cleaning Staff (cleaning_staff): sees only housekeeping tab and transitions room 203 to clean', async () => {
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

    expect(
      document.querySelector('[data-testid="nav-room-management"]').hidden
    ).toBe(true);
    expect(document.querySelector('[data-testid="nav-check-in"]').hidden).toBe(
      true
    );
    expect(
      document.querySelector('[data-testid="nav-housekeeping"]').hidden
    ).toBe(false);
    expect(document.querySelector('[data-testid="nav-staff"]').hidden).toBe(
      true
    );

    document.querySelector('[data-testid="hk-start-203"]').click();

    await waitFor(() => {
      expect(document.querySelector('[data-testid="hk-row-203"]')).toBeNull();
    });

    document.querySelector('[data-testid="hk-filter-cleaning"]').click();

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="hk-status-203"]').textContent
      ).toBe('cleaning');
    });

    document.querySelector('[data-testid="hk-finish-203"]').click();

    await waitFor(() => {
      expect(document.querySelector('[data-testid="hk-row-203"]')).toBeNull();
    });

    document.querySelector('[data-testid="hk-filter-all"]').click();

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="hk-status-203"]').textContent
      ).toBe('clean');
    });
  });

  test('Administrator (admin): logs in, creates a room category, and runs payroll in Staff & Payroll', async () => {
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

    navigateHash('#staff');

    await waitFor(() => {
      const staffView = document.querySelector('[data-testid="staff-view"]');
      expect(staffView).not.toBeNull();
      expect(staffView.textContent).toContain('Booking Staff One');
      expect(staffView.textContent).toContain('Cleaning Staff One');
    });

    document.querySelector('[data-testid="run-payroll-btn"]').click();

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="payroll-success"]').textContent
      ).toContain('Payroll executed successfully');
      expect(
        document.querySelector('[data-testid="payroll-count"]').textContent
      ).toBe('2');
    });
  });
});
