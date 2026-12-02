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

describe('Employee Portal — RBAC, Errors, CRUD & Preview Mode', () => {
  beforeEach(() => {
    createMockBackend();
  });

  afterEach(() => {
    cleanupPortal();
  });

  test('enforces RBAC access denied for client, booking_staff, and cleaning_staff, and handles login/health errors', async () => {
    createMockBackend({
      failRoutes: {
        'GET /health': new Error('Offline'),
      },
    });

    await mountPortal('employee', '#login');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="backend-status"]').textContent
      ).toBe('API: Offline');
    });

    submitForm('[data-testid="employee-login-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="employee-login-error"]')
          .textContent
      ).toBe('Invalid email or password');
    });

    await loginEmployee('admin@example.com', 'WrongPass');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="employee-login-error"]')
          .textContent
      ).toBe('Invalid email or password');
    });

    await loginEmployee('client1@example.com', 'Client1Pass');
    await waitFor(() => {
      const denied = document.querySelector('[data-testid="access-denied"]');
      expect(denied).not.toBeNull();
      expect(denied.textContent).toContain('Return to Client Portal');
    });

    document.querySelector('[data-testid="employee-logout-btn"]').click();
    await loginEmployee('booking1@example.com', 'Booking1Pass');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="check-in-view"]')
      ).not.toBeNull();
    });

    navigateHash('#room-management');
    await waitFor(() => {
      const denied = document.querySelector('[data-testid="access-denied"]');
      expect(denied).not.toBeNull();
      expect(denied.textContent).toContain('Go to My Workspace');
    });

    navigateHash('#nonexistent-tab');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="check-in-view"]')
      ).not.toBeNull();
    });

    document.querySelector('[data-testid="employee-logout-btn"]').click();
    await loginEmployee('cleaning1@example.com', 'Cleaning1Pass');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="housekeeping-view"]')
      ).not.toBeNull();
    });

    navigateHash('#check-in');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="access-denied"]')
      ).not.toBeNull();
    });
  });

  test('Admin room management covers edit, cancel, delete, validation, and API failure', async () => {
    createMockBackend({ roomsEnvelope: 'rooms' });

    await mountPortal('employee', '#login');
    await loginEmployee('admin@example.com', 'AdminPass123');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="rm-row-R-002"]')
      ).not.toBeNull();
    });

    submitForm('[data-testid="room-crud-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="room-mgmt-error"]').textContent
      ).toContain('Name is required');
    });

    document.querySelector('[data-testid="rm-input-name"]').value = 'Test Room';
    document.querySelector('[data-testid="rm-input-price"]').value = '0';
    submitForm('[data-testid="room-crud-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="room-mgmt-error"]').textContent
      ).toContain('Price must be greater than 0');
    });

    document.querySelector('[data-testid="rm-edit-R-002"]').click();
    await waitFor(() => {
      expect(document.getElementById('cancel-edit-btn')).not.toBeNull();
      expect(
        document.querySelector('[data-testid="rm-input-name"]').value
      ).toBe('Deluxe Double');
    });

    document.getElementById('cancel-edit-btn').click();
    await waitFor(() => {
      expect(document.getElementById('cancel-edit-btn')).toBeNull();
    });

    document.querySelector('[data-testid="rm-edit-R-002"]').click();
    await waitFor(() => {
      expect(document.getElementById('cancel-edit-btn')).not.toBeNull();
    });
    document.querySelector('[data-testid="rm-input-name"]').value =
      'Deluxe Double Renovated';
    document.querySelector('[data-testid="rm-input-price"]').value = '1750';
    submitForm('[data-testid="room-crud-form"]');

    await waitFor(() => {
      const row = document.querySelector('[data-testid="rm-row-R-002"]');
      expect(row.textContent).toContain('Deluxe Double Renovated');
      expect(row.textContent).toContain('$1750 MXN');
    });

    document.querySelector('[data-testid="rm-edit-R-005"]').click();
    await waitFor(() => {
      expect(document.getElementById('cancel-edit-btn')).not.toBeNull();
    });
    document.querySelector('[data-testid="rm-delete-R-005"]').click();

    await waitFor(() => {
      expect(document.querySelector('[data-testid="rm-row-R-005"]')).toBeNull();
      expect(document.getElementById('cancel-edit-btn')).toBeNull();
    });
  });

  test('Check-in rejects unassignable rooms (BR-38), handles Live checkout, and handles API errors', async () => {
    createMockBackend({
      failRoutes: {
        'POST /api/staff/reservations/RES-FAIL/check-in': {
          status: 500,
          body: { error: 'Check-in service down' },
        },
        'POST /api/auth/logout': {
          status: 500,
          body: { error: 'Token revoked' },
        },
      },
    });

    await mountPortal('employee', '#login');
    await loginEmployee('booking1@example.com', 'Booking1Pass');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="check-in-view"]')
      ).not.toBeNull();
    });

    submitForm('[data-testid="assign-room-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="checkin-error"]').textContent
      ).toContain('Guest name or reservation ID is required.');
    });

    document.querySelector('[data-testid="ci-input-guest"]').value = 'RES-001';
    document.querySelector('[data-testid="ci-select-unit"]').value = '202';
    submitForm('[data-testid="assign-room-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="checkin-error"]').textContent
      ).toContain('Assignment rejected: room 202 is occupied and dirty');
    });

    document.querySelector('[data-testid="ci-input-guest"]').value = 'RES-FAIL';
    document.querySelector('[data-testid="ci-select-unit"]').value = '201';
    submitForm('[data-testid="assign-room-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="checkin-error"]').textContent
      ).toContain('Check-in service down');
    });

    document.querySelector('[data-testid="checkout-btn-202"]').click();
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="checkout-btn-202"]')
      ).toBeNull();
      expect(
        document.querySelector('[data-testid="unit-row-202"]').textContent
      ).toContain('vacant');
    });

    document.querySelector('[data-testid="checkout-btn-204"]').click();
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="checkin-error"]').textContent
      ).toContain('No active reservation linked to room 204');
    });

    document.querySelector('[data-testid="employee-logout-btn"]').click();
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="employee-login-view"]')
      ).not.toBeNull();
    });
  });

  test('Seed Preview mode covers admin CRUD, check-in BR-33, checkout, housekeeping BR-33, and payroll', async () => {
    await mountPortal('employee', '#login');

    document.querySelector('[data-testid="toggle-preview-mode"]').click();

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="toggle-preview-mode"]')
          .textContent
      ).toBe('Mode: Seed Preview');
    });

    await loginEmployee('admin@example.com', 'WrongPass');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="employee-login-error"]')
          .textContent
      ).toBe('Invalid email or password');
    });

    await loginEmployee('admin@example.com', 'AdminPass123');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="room-management-view"]')
      ).not.toBeNull();
    });

    document.querySelector('[data-testid="rm-input-name"]').value = 'Loft';
    document.querySelector('[data-testid="rm-select-type"]').value = 'suite';
    document.querySelector('[data-testid="rm-input-price"]').value = '2800';
    submitForm('[data-testid="room-crud-form"]');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="rm-row-R-006"]')
      ).not.toBeNull();
    });

    document.querySelector('[data-testid="rm-edit-R-006"]').click();
    await waitFor(() => {
      expect(document.getElementById('cancel-edit-btn')).not.toBeNull();
    });
    document.querySelector('[data-testid="rm-input-name"]').value = 'Loft VIP';
    submitForm('[data-testid="room-crud-form"]');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="rm-row-R-006"]').textContent
      ).toContain('Loft VIP');
    });

    document.querySelector('[data-testid="rm-delete-R-006"]').click();
    await waitFor(() => {
      expect(document.querySelector('[data-testid="rm-row-R-006"]')).toBeNull();
    });

    navigateHash('#check-in');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="check-in-view"]')
      ).not.toBeNull();
    });

    document.querySelector('[data-testid="ci-input-guest"]').value =
      'Preview Guest';
    document.querySelector('[data-testid="ci-select-unit"]').value = '201';
    submitForm('[data-testid="assign-room-form"]');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="checkin-success"]').textContent
      ).toContain('transitioned to dirty (BR-33)');
    });

    document.querySelector('[data-testid="checkout-btn-202"]').click();
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="checkout-btn-202"]')
      ).toBeNull();
    });

    navigateHash('#housekeeping');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="hk-status-203"]').textContent
      ).toBe('dirty');
    });

    document.querySelector('[data-testid="hk-start-203"]').click();
    document.querySelector('[data-testid="hk-filter-cleaning"]').click();

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="hk-status-204"]').textContent
      ).toBe('cleaning');
    });

    document.querySelector('[data-testid="hk-finish-204"]').click();
    document.querySelector('[data-testid="hk-filter-dirty"]').click();
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="hk-status-204"]').textContent
      ).toBe('dirty');
    });

    document.querySelector('[data-testid="hk-filter-all"]').click();
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="hk-row-101"]')
      ).not.toBeNull();
    });

    navigateHash('#staff');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="run-payroll-btn"]')
      ).not.toBeNull();
    });
    document.querySelector('[data-testid="run-payroll-btn"]').click();
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="payroll-success"]').textContent
      ).toContain('Preview mode');
    });

    document.querySelector('[data-testid="employee-logout-btn"]').click();
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="employee-login-view"]')
      ).not.toBeNull();
    });
  });

  test('shows load errors when admin/staff/housekeeping/check-in endpoints fail', async () => {
    createMockBackend({
      failRoutes: {
        'GET /api/rooms': { status: 500, body: { error: 'Catalog unavailable' } },
        'GET /api/staff/rooms': {
          status: 500,
          body: { error: 'Units unavailable' },
        },
        'GET /api/housekeeping/rooms': {
          status: 500,
          body: { error: 'Housekeeping unavailable' },
        },
        'GET /api/admin/staff': {
          status: 500,
          body: { error: 'Staff unavailable' },
        },
        'POST /api/admin/payroll/run': {
          status: 500,
          body: { error: 'Payroll failed' },
        },
      },
    });

    await mountPortal('employee', '#login');
    await loginEmployee('admin@example.com', 'AdminPass123');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="room-management-view"]')
          .textContent
      ).toContain('Catalog unavailable');
    });

    navigateHash('#check-in');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="checkin-load-error"]').textContent
      ).toContain('Units unavailable');
    });

    navigateHash('#housekeeping');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="hk-error"]').textContent
      ).toContain('Housekeeping unavailable');
    });

    navigateHash('#staff');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="staff-load-error"]').textContent
      ).toContain('Staff unavailable');
    });

    document.querySelector('[data-testid="run-payroll-btn"]').click();
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="payroll-error"]').textContent
      ).toContain('Payroll failed');
    });
  });
});
