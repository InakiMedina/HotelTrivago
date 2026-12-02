import { afterEach, beforeEach, describe, expect, test } from 'vitest';
import {
  cleanupPortal,
  mountPortal,
  navigateHash,
  submitForm,
  waitFor,
} from './helpers/dom.js';
import { createMockBackend } from './helpers/mockApi.js';

describe('Client Portal — Edge Cases, Errors & Preview Mode', () => {
  beforeEach(() => {
    createMockBackend();
  });

  afterEach(() => {
    cleanupPortal();
  });

  test('shows API Offline when health fails and displays search/API errors', async () => {
    createMockBackend({
      failRoutes: {
        'GET /health': new Error('Network down'),
        'GET /api/rooms': { status: 500, body: { error: 'Backend exploded' } },
      },
    });

    await mountPortal('client', '#rooms');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="backend-status"]').textContent
      ).toBe('API: Offline');
      expect(
        document.querySelector('[data-testid="search-error"]').textContent
      ).toContain('Backend exploded');
      expect(document.querySelector('[data-testid="empty-rooms"]')).not.toBeNull();
    });

    // Client-side search & price validation error
    document.querySelector('[data-testid="input-check-in"]').value = '2020-01-01';
    document.querySelector('[data-testid="input-min-price"]').value = '3000';
    document.querySelector('[data-testid="input-max-price"]').value = '1000';
    submitForm('[data-testid="search-form"]');

    await waitFor(() => {
      const err = document.querySelector('[data-testid="search-error"]');
      expect(err.hidden).toBe(false);
      expect(err.textContent).toContain('Check-in date must be today or later.');
      expect(err.textContent).toContain(
        'Minimum price cannot be greater than maximum price.'
      );
    });
  });

  test('Seed Preview mode supports local filtering, sorting, room detail, auth, booking, and reset', async () => {
    createMockBackend({
      failRoutes: {
        'GET /health': { status: 200, body: { status: 'degraded' } },
      },
    });

    await mountPortal('client', '#rooms');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="backend-status"]').textContent
      ).toBe('API: Offline');
    });

    // Toggle to Seed Preview
    document.querySelector('[data-testid="toggle-preview-mode"]').click();

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="toggle-preview-mode"]').textContent
      ).toBe('Mode: Seed Preview');
      expect(document.querySelectorAll('[data-testid^="room-card-"]').length).toBe(5);
    });

    // Local filter: minPrice + maxPrice + roomType + amenities + sort desc
    document.querySelector('[data-testid="input-min-price"]').value = '1000';
    document.querySelector('[data-testid="input-max-price"]').value = '2600';
    document.querySelector('[data-testid="select-room-type"]').value = 'suite';
    document.querySelector('[data-testid="amenity-minibar"]').checked = true;
    document.querySelector('[data-testid="select-sort"]').value = 'price_desc';
    submitForm('[data-testid="search-form"]');

    await waitFor(() => {
      const cards = Array.from(
        document.querySelectorAll('[data-testid^="room-card-"]')
      ).map((el) => el.getAttribute('data-testid'));
      expect(cards).toEqual(['room-card-R-004', 'room-card-R-003']);
    });

    // Local sort asc
    document.querySelector('[data-testid="select-sort"]').value = 'price_asc';
    submitForm('[data-testid="search-form"]');

    await waitFor(() => {
      const cards = Array.from(
        document.querySelectorAll('[data-testid^="room-card-"]')
      ).map((el) => el.getAttribute('data-testid'));
      expect(cards).toEqual(['room-card-R-003', 'room-card-R-004']);
    });

    // Room not found in preview mode
    navigateHash('#room/R-999');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="room-not-found"]')
      ).not.toBeNull();
    });

    // Register in preview mode (duplicate & success)
    navigateHash('#register');
    await waitFor(() => {
      expect(document.querySelector('[data-testid="register-form"]')).not.toBeNull();
    });
    document.querySelector('[data-testid="register-email"]').value =
      'client1@example.com';
    document.querySelector('[data-testid="register-password"]').value = 'ValidPass123';
    submitForm('[data-testid="register-form"]');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="register-error"]').textContent
      ).toBe('email already registered');
    });

    document.querySelector('[data-testid="register-email"]').value =
      'preview@example.com';
    submitForm('[data-testid="register-form"]');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="register-success"]').textContent
      ).toContain('preview mode');
    });

    // Login in preview mode (invalid & valid)
    navigateHash('#login');
    await waitFor(() => {
      expect(document.querySelector('[data-testid="login-form"]')).not.toBeNull();
    });
    document.querySelector('[data-testid="login-email"]').value =
      'client1@example.com';
    document.querySelector('[data-testid="login-password"]').value = 'WrongPass1';
    submitForm('[data-testid="login-form"]');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="login-error"]').textContent
      ).toBe('Invalid email or password');
    });

    document.querySelector('[data-testid="login-password"]').value = 'Client1Pass';
    submitForm('[data-testid="login-form"]');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="user-display-name"]').textContent
      ).toBe('Client One');
    });

    // Booking in preview mode + input event total recalculation + capacity error (BR-04)
    navigateHash('#room/R-001');
    await waitFor(() => {
      expect(document.querySelector('[data-testid="booking-form"]')).not.toBeNull();
    });

    document.querySelector('[data-testid="booking-rooms"]').value = '1';
    document.querySelector('[data-testid="booking-guests"]').value = '3';
    document
      .querySelector('[data-testid="booking-form"]')
      .dispatchEvent(new Event('input', { bubbles: true }));
    submitForm('[data-testid="booking-form"]');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="booking-error"]').textContent
      ).toContain('allows up to 2 guest(s) per room');
    });

    document.querySelector('[data-testid="booking-guests"]').value = '2';
    submitForm('[data-testid="booking-form"]');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="booking-success"]').textContent
      ).toContain('Preview mode');
    });

    // Logout in preview mode
    document.querySelector('[data-testid="logout-btn"]').click();
    await waitFor(() => {
      expect(document.querySelector('[data-testid="login-view"]')).not.toBeNull();
    });
  });

  test('handles Live API room-not-found, auth errors, password reset, account guard, and booking errors', async () => {
    createMockBackend({
      roomsEnvelope: 'rooms',
      failRoutes: {
        'POST /api/reservations': { status: 409, body: { error: 'Overbooking limit exceeded' } },
        'POST /api/auth/logout': { status: 500, body: { error: 'Already expired' } },
      },
    });

    await mountPortal('client', '#account');

    // Unauthenticated #account redirects to #login
    await waitFor(() => {
      expect(document.querySelector('[data-testid="login-view"]')).not.toBeNull();
    });

    // Empty login fields
    submitForm('[data-testid="login-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="login-error"]').textContent
      ).toBe('Invalid email or password');
    });

    // Live API 401 login
    document.querySelector('[data-testid="login-email"]').value =
      'client1@example.com';
    document.querySelector('[data-testid="login-password"]').value = 'WrongPass1';
    submitForm('[data-testid="login-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="login-error"]').textContent
      ).toBe('Invalid email or password');
    });

    // Register validation errors + 409 duplicate
    navigateHash('#register');
    await waitFor(() => {
      expect(document.querySelector('[data-testid="register-form"]')).not.toBeNull();
    });
    document.querySelector('[data-testid="register-email"]').value = 'bademail';
    document.querySelector('[data-testid="register-password"]').value = 'ValidPass123';
    submitForm('[data-testid="register-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="register-error"]').textContent
      ).toBe('invalid email');
    });

    document.querySelector('[data-testid="register-email"]').value =
      'short@example.com';
    document.querySelector('[data-testid="register-password"]').value = 'Abc12';
    submitForm('[data-testid="register-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="register-error"]').textContent
      ).toContain('password length');
    });

    document.querySelector('[data-testid="register-email"]').value =
      'client1@example.com';
    document.querySelector('[data-testid="register-password"]').value = 'ValidPass123';
    submitForm('[data-testid="register-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="register-error"]').textContent
      ).toBe('email already registered');
    });

    // Password reset view (request + confirm + token reuse error)
    navigateHash('#reset-password?token=one-time-tok');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="reset-token"]').value
      ).toBe('one-time-tok');
    });

    // Invalid email on reset request
    document.querySelector('[data-testid="reset-email"]').value = 'bad';
    submitForm('[data-testid="reset-request-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="reset-error"]').textContent
      ).toBe('invalid email');
    });

    // Valid email on reset request
    document.querySelector('[data-testid="reset-email"]').value =
      'client2@example.com';
    submitForm('[data-testid="reset-request-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="reset-success"]').textContent
      ).toContain('valid for 10 minutes');
    });

    // Missing token on confirm
    document.querySelector('[data-testid="reset-token"]').value = '';
    submitForm('[data-testid="reset-confirm-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="reset-error"]').textContent
      ).toBe('Reset token is required.');
    });

    // Invalid password on confirm
    document.querySelector('[data-testid="reset-token"]').value = 'one-time-tok';
    document.querySelector('[data-testid="reset-new-password"]').value = 'short';
    submitForm('[data-testid="reset-confirm-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="reset-error"]').textContent
      ).toContain('password length');
    });

    // Valid confirm (first use succeeds, second use fails)
    document.querySelector('[data-testid="reset-new-password"]').value =
      'NewPass2026';
    submitForm('[data-testid="reset-confirm-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="reset-success"]').textContent
      ).toContain('Password updated successfully');
    });

    submitForm('[data-testid="reset-confirm-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="reset-error"]').textContent
      ).toContain('already used');
    });

    // Room not found (Live API 404)
    navigateHash('#room/R-999');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="room-not-found"]')
      ).not.toBeNull();
    });

    // Login validly, trigger Live API booking 409 error, and test logout when API errors
    navigateHash('#login');
    await waitFor(() => {
      expect(document.querySelector('[data-testid="login-form"]')).not.toBeNull();
    });
    document.querySelector('[data-testid="login-email"]').value =
      'client1@example.com';
    document.querySelector('[data-testid="login-password"]').value = 'Client1Pass';
    submitForm('[data-testid="login-form"]');
    await waitFor(() => {
      expect(document.querySelector('[data-testid="rooms-list"]')).not.toBeNull();
    });

    navigateHash('#room/R-002');
    await waitFor(() => {
      expect(document.querySelector('[data-testid="booking-form"]')).not.toBeNull();
    });
    submitForm('[data-testid="booking-form"]');
    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="booking-error"]').textContent
      ).toContain('Overbooking limit exceeded');
    });

    document.querySelector('[data-testid="logout-btn"]').click();
    await waitFor(() => {
      expect(document.querySelector('[data-testid="login-view"]')).not.toBeNull();
      expect(localStorage.getItem('hoteltrivago_token')).toBeNull();
    });
  });
});
