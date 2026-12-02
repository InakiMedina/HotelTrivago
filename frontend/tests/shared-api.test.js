import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import {
  ApiError,
  ENDPOINTS,
  apiRequest,
  cancelReservation,
  confirmPasswordReset,
  createPaymentCard,
  createReservation,
  deleteRoomType,
  fetchAdminStaff,
  fetchCurrentUser,
  fetchHousekeepingRooms,
  fetchMyReservations,
  fetchPaymentCards,
  fetchPayrollHistory,
  fetchRooms,
  fetchStaffReservations,
  fetchStaffRooms,
  finishHousekeepingRoom,
  requestPasswordReset,
  runPayroll,
  staffCheckIn,
  staffCheckOut,
  startHousekeepingRoom,
  updateRoomType,
} from '../src/shared/api.js';
import { clearSession, getToken, saveSession } from '../src/shared/auth.js';

describe('Shared API Client — Unit Tests', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    clearSession();
  });

  test('ENDPOINTS builds parameterized routes for rooms, reservations, staff, housekeeping, and cards', () => {
    expect(ENDPOINTS.rooms.detail('R-002')).toBe('/api/rooms/R-002');
    expect(ENDPOINTS.reservations.cancel('RES-1')).toBe(
      '/api/reservations/RES-1/cancel'
    );
    expect(ENDPOINTS.adminRooms.update('R-002')).toBe('/api/admin/rooms/R-002');
    expect(ENDPOINTS.staff.checkIn('RES-1')).toBe(
      '/api/staff/reservations/RES-1/check-in'
    );
    expect(ENDPOINTS.staff.checkOut('RES-1')).toBe(
      '/api/staff/reservations/RES-1/check-out'
    );
    expect(ENDPOINTS.housekeeping.start('203')).toBe(
      '/api/housekeeping/rooms/203/start'
    );
    expect(ENDPOINTS.housekeeping.finish('203')).toBe(
      '/api/housekeeping/rooms/203/finish'
    );
    expect(ENDPOINTS.cards.remove('card 1')).toBe('/api/payment-cards/card%201');
  });

  test('apiRequest handles FormData, text responses, 401 session clear, and error formats', async () => {
    saveSession({
      token: 'secret-jwt',
      user: { email: 'u@example.com', role: 'user' },
    });

    const formData = new FormData();
    formData.append('photo', 'demo');

    globalThis.fetch = vi.fn().mockResolvedValueOnce({
      ok: true,
      status: 200,
      headers: { get: () => 'text/plain' },
      text: async () => 'plain-ok',
    });

    const textRes = await apiRequest('/api/upload', {
      method: 'POST',
      body: formData,
    });
    expect(textRes).toBe('plain-ok');
    const [, uploadInit] = globalThis.fetch.mock.calls[0];
    expect(uploadInit.headers.Authorization).toBe('Bearer secret-jwt');
    expect(uploadInit.headers['Content-Type']).toBeUndefined();
    expect(uploadInit.body).toBe(formData);

    globalThis.fetch = vi.fn().mockResolvedValueOnce({
      ok: false,
      status: 401,
      headers: { get: () => 'application/json' },
      json: async () => ({ message: 'Session expired' }),
    });

    await expect(apiRequest('/api/protected')).rejects.toMatchObject({
      name: 'ApiError',
      status: 401,
      message: 'Session expired',
    });
    expect(getToken()).toBeNull();

    globalThis.fetch = vi.fn().mockResolvedValueOnce({
      ok: false,
      status: 503,
      headers: { get: () => null },
      text: async () => 'Service Unavailable',
    });

    await expect(apiRequest('/api/down', { auth: false })).rejects.toThrow(
      'HTTP 503'
    );

    const err = new ApiError('Custom', 400);
    expect(err.data).toBeNull();
  });

  test('wrapper functions call expected endpoints and query strings', async () => {
    globalThis.fetch = vi.fn(async () => ({
      ok: true,
      status: 200,
      headers: { get: () => 'application/json' },
      json: async () => ({ ok: true }),
    }));

    await fetchCurrentUser();
    await requestPasswordReset('  u2@example.com  ');
    await confirmPasswordReset('tok-1', 'NewPass123');
    await fetchRooms();
    await fetchRooms({
      room_type: 'double',
      min_price: '',
      amenities: ['wifi', 'balcony'],
    });
    await fetchMyReservations();
    await createReservation({ room_type_id: 'R-002' });
    await fetchPaymentCards();
    await createPaymentCard({ holder_name: 'Guest' });
    await cancelReservation('RES-001');
    await updateRoomType('R-002', { name: 'Updated' });
    await deleteRoomType('R-002');
    await fetchStaffRooms({ assignable: 'true' });
    await fetchStaffReservations({ status: 'reserved' });
    await staffCheckIn('RES-001', { room_id: '201' });
    await staffCheckOut('RES-001');
    await fetchHousekeepingRooms();
    await startHousekeepingRoom('203');
    await finishHousekeepingRoom('203');
    await fetchAdminStaff();
    await fetchPayrollHistory();
    await runPayroll();

    const calledUrls = globalThis.fetch.mock.calls.map(([url]) => url);
    expect(calledUrls).toEqual([
      '/api/auth/me',
      '/api/auth/password-reset/request',
      '/api/auth/password-reset/confirm',
      '/api/rooms',
      '/api/rooms?room_type=double&amenities=wifi&amenities=balcony',
      '/api/reservations',
      '/api/reservations',
      '/api/payment-cards',
      '/api/payment-cards',
      '/api/reservations/RES-001/cancel',
      '/api/admin/rooms/R-002',
      '/api/admin/rooms/R-002',
      '/api/staff/rooms?assignable=true',
      '/api/staff/reservations?status=reserved',
      '/api/staff/reservations/RES-001/check-in',
      '/api/staff/reservations/RES-001/check-out',
      '/api/housekeeping/rooms?status=needs_cleaning',
      '/api/housekeeping/rooms/203/start',
      '/api/housekeeping/rooms/203/finish',
      '/api/admin/staff',
      '/api/admin/payroll',
      '/api/admin/payroll/run',
    ]);
  });
});
