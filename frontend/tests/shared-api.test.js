import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import {
  ApiError,
  ENDPOINTS,
  apiRequest,
  confirmPasswordReset,
  deleteRoomType,
  fetchCurrentUser,
  fetchRooms,
  requestPasswordReset,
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

  test('ENDPOINTS builds parameterized routes for rooms, admin rooms, and cards', () => {
    expect(ENDPOINTS.rooms.detail('R-002')).toBe('/api/rooms/R-002');
    expect(ENDPOINTS.adminRooms.update('R-002')).toBe('/api/admin/rooms/R-002');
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

    // 401 with auth=true clears session and throws ApiError with data.message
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

    // Non-JSON error falls back to HTTP status message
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
    await updateRoomType('R-002', { name: 'Updated' });
    await deleteRoomType('R-002');

    const calledUrls = globalThis.fetch.mock.calls.map(([url]) => url);
    expect(calledUrls).toEqual([
      '/api/auth/me',
      '/api/auth/password-reset/request',
      '/api/auth/password-reset/confirm',
      '/api/rooms',
      '/api/rooms?room_type=double&amenities=wifi&amenities=balcony',
      '/api/admin/rooms/R-002',
      '/api/admin/rooms/R-002',
    ]);
  });
});
