import { afterEach, beforeEach, describe, expect, test } from 'vitest';
import {
  cleanupPortal,
  mountPortal,
  navigateHash,
  submitForm,
  waitFor,
} from './helpers/dom.js';
import { createMockBackend } from './helpers/mockApi.js';

describe('Client Portal — Happy Path Mock Tests', () => {
  let mockBackend;

  beforeEach(() => {
    mockBackend = createMockBackend();
  });

  afterEach(() => {
    cleanupPortal();
  });

  test('Anonymous Visitor: checks API health, filters rooms, views R-002 detail, and registers', async () => {
    await mountPortal('client', '#rooms');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="backend-status"]').textContent
      ).toBe('API: Online');
      expect(
        document.querySelectorAll('[data-testid^="room-card-"]').length
      ).toBe(5);
      expect(
        document.querySelector('[data-testid="nav-employee-portal"]')
      ).toBeNull();
    });

    document.querySelector('[data-testid="select-room-type"]').value = 'double';
    document.querySelector('[data-testid="amenity-balcony"]').checked = true;
    document.querySelector('[data-testid="select-sort"]').value = 'price_asc';
    submitForm('[data-testid="search-form"]');

    await waitFor(() => {
      const cards = document.querySelectorAll('[data-testid^="room-card-"]');
      expect(cards.length).toBe(1);
      expect(
        document.querySelector('[data-testid="room-card-R-002"]')
      ).not.toBeNull();
    });

    navigateHash('#room/R-002');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="room-detail-name"]').textContent
      ).toBe('Deluxe Double');
      expect(
        document.querySelectorAll('[data-testid^="room-photo-"]').length
      ).toBe(3);
      expect(
        document.querySelector('[data-testid="room-detail-amenities"]')
          .textContent
      ).toBe('Wi-Fi, Balcony');
      expect(
        document.querySelector('[data-testid="room-detail-price"]').textContent
      ).toContain('1500');
    });

    navigateHash('#register');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="register-form"]')
      ).not.toBeNull();
    });

    document.querySelector('[data-testid="register-first-name"]').value = 'New';
    document.querySelector('[data-testid="register-last-name"]').value =
      'Guest';
    document.querySelector('[data-testid="register-email"]').value =
      'newuser@example.com';
    document.querySelector('[data-testid="register-password"]').value =
      'ValidPass123';
    submitForm('[data-testid="register-form"]');

    await waitFor(() => {
      const success = document.querySelector('[data-testid="register-success"]');
      expect(success.hidden).toBe(false);
      expect(success.textContent).toContain('Account created successfully');
    });
  });

  test('Registered Client (user): logs in, books R-002, cancels in My Account, and logs out', async () => {
    await mountPortal('client', '#login');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="login-form"]')
      ).not.toBeNull();
    });

    document.querySelector('[data-testid="login-email"]').value =
      'client1@example.com';
    document.querySelector('[data-testid="login-password"]').value =
      'Client1Pass';
    submitForm('[data-testid="login-form"]');

    await waitFor(() => {
      const greeting = document.querySelector(
        '[data-testid="user-display-name"]'
      );
      expect(greeting.hidden).toBe(false);
      expect(greeting.textContent).toBe('Client One');
      expect(
        document.querySelector('[data-testid="rooms-list"]')
      ).not.toBeNull();
    });

    navigateHash('#room/R-002');

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="booking-form"]')
      ).not.toBeNull();
    });

    document.querySelector('[data-testid="booking-rooms"]').value = '1';
    document.querySelector('[data-testid="booking-guests"]').value = '2';
    document.querySelector('[data-testid="booking-card-holder"]').value =
      'Client One';
    document.querySelector('[data-testid="booking-card-number"]').value =
      '4111111111111111';
    document.querySelector('[data-testid="booking-card-cvv"]').value = '123';
    submitForm('[data-testid="booking-form"]');

    await waitFor(() => {
      const success = document.querySelector('[data-testid="booking-success"]');
      expect(success.hidden).toBe(false);
      expect(success.textContent).toContain('Reservation created successfully');
    });

    const createdRes = mockBackend.reservations.find(
      (r) => r.rooms?.[0]?.room_type_id === 'R-002'
    );
    expect(createdRes).toBeDefined();
    expect(createdRes.rooms).toEqual([
      { room_type_id: 'R-002', quantity: 1 },
    ]);
    expect(createdRes.card_id).toBe(mockBackend.paymentCards[0].id);
    expect(mockBackend.paymentCards[0].last4).toBe('1111');
    expect(mockBackend.paymentCards[0]).not.toHaveProperty('card_number');
    expect(mockBackend.paymentCards[0]).not.toHaveProperty('cvv');

    navigateHash('#room/R-002');
    await waitFor(() => {
      expect(document.querySelector('[data-testid="booking-card"]').value).toBe(
        mockBackend.paymentCards[0].id
      );
    });
    expect(
      document.querySelector('[data-testid="booking-new-card"]').hidden
    ).toBe(true);

    navigateHash('#account');

    await waitFor(() => {
      const account = document.querySelector('[data-testid="account-view"]');
      expect(account).not.toBeNull();
      expect(account.textContent).toContain('Client One');
      expect(
        document.querySelector(
          `[data-testid="cancel-reservation-${createdRes.id}"]`
        )
      ).not.toBeNull();
    });

    document
      .querySelector(`[data-testid="cancel-reservation-${createdRes.id}"]`)
      .click();

    await waitFor(() => {
      expect(
        document.querySelector(
          `[data-testid="reservation-status-${createdRes.id}"]`
        ).textContent
      ).toBe('cancelled');
    });

    document.querySelector('[data-testid="logout-btn"]').click();

    await waitFor(() => {
      expect(
        document.querySelector('[data-testid="login-view"]')
      ).not.toBeNull();
      expect(localStorage.getItem('hoteltrivago_token')).toBeNull();
    });
  });
});
