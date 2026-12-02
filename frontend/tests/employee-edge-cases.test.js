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

    // Empty login
    submitForm('[data-testid="employee-login-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="employee-login-error"]').textContent
      ).toBe('Invalid email or password');
    });

    // Invalid credentials (401)
    await loginEmployee('admin@example.com', 'WrongPass');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="employee-login-error"]').textContent
      ).toBe('Invalid email or password');
    });

    // Client role (U-01) denied employee portal
    await loginEmployee('client1@example.com', 'Client1Pass');
    await waitFor(() => {
      const denied = document.querySelector('[data-testid="access-denied"]');
      expect(denied).not.toBeNull();
      expect(denied.textContent).toContain('Return to Client Portal');
    });

    // Logout client and log in as booking_staff -> denied room-management
    document.querySelector('[data-testid="employee-logout-btn"]').click();
    await loginEmployee('booking1@example.com', 'Booking1Pass');
    await waitFor(() => {
      expect(document.querySelector('[data-testid="check-in-view"]')).not.toBeNull();
    });

    navigateHash('#room-management');
    await waitFor(() => {
      const denied = document.querySelector('[data-testid="access-denied"]');
      expect(denied).not.toBeNull();
      expect(denied.textContent).toContain('Go to My Workspace');
    });

    // Unknown section redirects to default workspace
    navigateHash('#nonexistent-tab');
    await waitFor(() => {
      expect(document.querySelector('[data-testid="check-in-view"]')).not.toBeNull();
    });

    // Cleaning staff denied check-in
    document.querySelector('[data-testid="employee-logout-btn"]').click();
    await loginEmployee('cleaning1@example.com', 'Cleaning1Pass');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="housekeeping-view"]')
      ).not.toBeNull();
    });

    navigateHash('#check-in');
    await waitFor(() => {
      expect(document.querySelector('[data-testid="access-denied"]')).not.toBeNull();
    });
  });

  test('Admin room management covers edit, cancel, delete, validation, and API failure', async () => {
    createMockBackend({ roomsEnvelope: 'rooms' });

    await mountPortal('employee', '#login');
    await loginEmployee('admin@example.com', 'AdminPass123');

    await waitFor(() => {
      expect(document.querySelector('[data-testid="rm-row-R-002"]')).not.toBeNull();
    });

    // Validation errors: empty name & invalid price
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

    // Edit R-002 then cancel edit
    document.querySelector('[data-testid="rm-edit-R-002"]').click();
    await waitFor(() => {
      expect(document.getElementById('cancel-edit-btn')).not.toBeNull();
      expect(document.querySelector('[data-testid="rm-input-name"]').value).toBe(
        'Deluxe Double'
      );
    });

    document.getElementById('cancel-edit-btn').click();
    await waitFor(() => {
      expect(document.getElementById('cancel-edit-btn')).toBeNull();
    });

    // Edit R-002 and save changes (PUT)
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

    // Delete R-005 while editing it (DELETE)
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

  test('Check-in rejects unassignable rooms (BR-38), handles checkout, and handles API errors', async () => {
    createMockBackend({
      failRoutes: {
        'POST /api/check-in': { status: 500, body: { error: 'Check-in service down' } },
        'POST /api/auth/logout': { status: 500, body: { error: 'Token revoked' } },
      },
    });

    await mountPortal('employee', '#login');
    await loginEmployee('booking1@example.com', 'Booking1Pass');

    await waitFor(() => {
      expect(document.querySelector('[data-testid="check-in-view"]')).not.toBeNull();
    });

    // Missing guest name
    submitForm('[data-testid="assign-room-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="checkin-error"]').textContent
      ).toContain('Guest name or reservation ID is required.');
    });

    // Occupied/dirty room 202 rejected (BR-38)
    document.querySelector('[data-testid="ci-input-guest"]').value = 'Guest X';
    document.querySelector('[data-testid="ci-select-unit"]').value = '202';
    submitForm('[data-testid="assign-room-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="checkin-error"]').textContent
      ).toContain('Assignment rejected: room 202 is occupied and dirty');
    });

    // Live API error on valid room 201
    document.querySelector('[data-testid="ci-select-unit"]').value = '201';
    submitForm('[data-testid="assign-room-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="checkin-error"]').textContent
      ).toContain('Check-in service down');
    });

    // Check out occupied rooms 202 (dirty) and 204 (cleaning)
    document.querySelector('[data-testid="checkout-btn-202"]').click();
    await waitFor(() => {
      expect(document.querySelector('[data-testid="checkout-btn-202"]')).toBeNull();
      expect(
        document.querySelector('[data-testid="unit-row-202"]').textContent
      ).toContain('vacant');
    });

    document.querySelector('[data-testid="checkout-btn-204"]').click();
    await waitFor(() => {
      expect(document.querySelector('[data-testid="checkout-btn-204"]')).toBeNull();
    });

    // Logout still clears session when backend logout errors
    document.querySelector('[data-testid="employee-logout-btn"]').click();
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="employee-login-view"]')
      ).not.toBeNull();
    });
  });

  test('Seed Preview mode covers admin CRUD, check-in BR-33, and occupied housekeeping BR-33', async () => {
    await mountPortal('employee', '#login');

    // Toggle Seed Preview
    document.querySelector('[data-testid="toggle-preview-mode"]').click();

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="toggle-preview-mode"]').textContent
      ).toBe('Mode: Seed Preview');
    });

    // Invalid preview login
    await loginEmployee('admin@example.com', 'WrongPass');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="employee-login-error"]').textContent
      ).toBe('Invalid email or password');
    });

    // Valid preview login as admin
    await loginEmployee('admin@example.com', 'AdminPass123');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="room-management-view"]')
      ).not.toBeNull();
    });

    // Create, edit, and delete in preview mode
    document.querySelector('[data-testid="rm-input-name"]').value = 'Loft';
    document.querySelector('[data-testid="rm-select-type"]').value = 'suite';
    document.querySelector('[data-testid="rm-input-price"]').value = '2800';
    submitForm('[data-testid="room-crud-form"]');

    await waitFor(() => {
      expect(document.querySelector('[data-testid="rm-row-R-006"]')).not.toBeNull();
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

    // Preview mode check-in transitions room 201 to occupied/dirty
    navigateHash('#check-in');
    await waitFor(() => {
      expect(document.querySelector('[data-testid="check-in-view"]')).not.toBeNull();
    });

    document.querySelector('[data-testid="ci-input-guest"]').value = 'Preview Guest';
    document.querySelector('[data-testid="ci-select-unit"]').value = '201';
    submitForm('[data-testid="assign-room-form"]');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="checkin-success"]').textContent
      ).toContain('transitioned to dirty (BR-33)');
    });

    // Housekeeping: finishing an occupied room (204) keeps it dirty (BR-33)
    navigateHash('#housekeeping');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="hk-status-204"]').textContent
      ).toBe('cleaning');
    });

    document.querySelector('[data-testid="hk-finish-204"]').click();
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="hk-status-204"]').textContent
      ).toBe('dirty');
    });

    // Filter toggles (All -> Needs Cleaning)
    document.querySelector('[data-testid="hk-filter-all"]').click();
    await waitFor(() => {
      expect(document.querySelector('[data-testid="hk-row-101"]')).not.toBeNull();
    });
    document.querySelector('[data-testid="hk-filter-dirty"]').click();
    await waitFor(() => {
      expect(document.querySelector('[data-testid="hk-row-101"]')).toBeNull();
    });

    // Logout in preview mode
    document.querySelector('[data-testid="employee-logout-btn"]').click();
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="employee-login-view"]')
      ).not.toBeNull();
    });
  });

  test('shows Room Management load error when GET /api/rooms fails', async () => {
    createMockBackend({
      failRoutes: {
        'GET /api/rooms': { status: 500, body: { error: 'Catalog unavailable' } },
      },
    });

    await mountPortal('employee', '#login');
    await loginEmployee('admin@example.com', 'AdminPass123');

    await waitFor(() => {
      const view = document.querySelector('[data-testid="room-management-view"]');
      expect(view).not.toBeNull();
      expect(view.textContent).toContain('Catalog unavailable');
    });
  });
});
